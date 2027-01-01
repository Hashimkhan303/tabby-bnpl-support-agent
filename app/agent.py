import csv
import json
import re
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from groq import Groq
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app import config

BASE_DIR = Path(__file__).resolve().parent.parent
KB_PATH = BASE_DIR / "data" / "knowledge_base.json"
LOG_FILE = BASE_DIR / "conversation_log.csv"

# ---- Knowledge base (loaded once) ----
with open(KB_PATH, encoding="utf-8") as f:
    knowledge_base = json.load(f)

tabby_facts = [item["text"] for item in knowledge_base]
fact_sources = [item["source"] for item in knowledge_base]


def _stem(word):
    """Very simple stemmer so plan/plans, see/sees, decline/declined match."""
    if len(word) > 3:
        for suffix in ("ing", "ed", "s"):
            if word.endswith(suffix):
                word = word[: -len(suffix)]
                break
    if len(word) > 4 and word.endswith("e"):
        word = word[:-1]
    return word


def tokenize(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [_stem(w) for w in words if w not in ENGLISH_STOP_WORDS]


vectorizer = TfidfVectorizer(
    tokenizer=tokenize,
    lowercase=False,
    token_pattern=None,
    ngram_range=(1, 2),
    sublinear_tf=True,
)
embeddings = vectorizer.fit_transform(tabby_facts).toarray()

# ---- Groq client (created on first use) ----
_client = None


def get_client():
    global _client
    if _client is None:
        key = config.get_api_key()
        if not key:
            raise RuntimeError("GROQ_API_KEY is not set")
        _client = Groq(
            api_key=key,
            timeout=config.REQUEST_TIMEOUT_SECONDS,
            max_retries=config.MAX_RETRIES,
        )
    return _client


tools = [
    {
        "type": "function",
        "function": {
            "name": "escalate_to_support",
            "description": "Escalate to human support for account-specific or personal-data questions",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "enum": ["transaction_status", "payment_schedule",
                               "available_balance", "purchase_declined", "account_verification", "other_account_issue"]},
                    "message": {"type": "string"}
                },
                "required": ["reason", "message"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "answer_from_knowledge_base",
            "description": "Answer general policy questions using the knowledge base",
            "parameters": {
                "type": "object",
                "properties": {"answer": {"type": "string"}},
                "required": ["answer"]
            }
        }
    }
]

system_prompt_tool = """
You are this business's AI customer support assistant.

RULES:
1. If a question asks about the user's SPECIFIC account, transaction, balance, or personal status — use escalate_to_support.
2. If a question is about GENERAL policies or how the business works — use answer_from_knowledge_base.
3. Use ONLY the facts given in the Context. If the Context does not contain the answer, say you do not have that information and suggest contacting Tabby support. Never add conditions, fees, amounts, or timeframes that are not in the Context.
4. If a question is unrelated to the business's services, politely say you can only help with questions about the business's services and policies.
5. Be helpful, professional, and concise.
6. When using escalate_to_support, write the message as a short, polite note addressed directly to the customer, for example: "I can't see your account details, so our support team will help you with this." Never repeat the customer's question and never describe the customer in the third person.
"""


def get_relevant_facts(question, top_k=5):
    """Returns a list of (fact_id, fact_text) for the best matches."""
    question_vector = vectorizer.transform([question]).toarray()[0]
    similarities = cosine_similarity([question_vector], embeddings)[0]
    top_indices = np.argsort(similarities)[-top_k:][::-1]
    return [(int(i), tabby_facts[i]) for i in top_indices]


def log_interaction(question, response_type, answer, response_time=None, tokens_used=None):
    try:
        file_exists = LOG_FILE.is_file()
        with open(LOG_FILE, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["timestamp", "question", "response_type", "answer",
                                 "response_time_sec", "tokens_used"])
            writer.writerow([datetime.now().isoformat(), question, response_type,
                             answer, response_time, tokens_used])
    except OSError:
        pass  # a logging problem must never break an answer


def answer_question(message: str, history: list) -> dict:
    """
    message: the user's new question
    history: earlier messages, like [{"role": "user", "content": "..."}, ...]
    Returns: {"reply", "escalated", "response_type", "sources", "response_time", "tokens_used"}
    """
    start_time = time.time()
    facts = get_relevant_facts(message)
    context = " ".join(text for _, text in facts)
    sources = [fact_id for fact_id, _ in facts]

    messages = [{"role": "system", "content": system_prompt_tool}] + history + \
               [{"role": "user", "content": f"Context: {context}\n\nQuestion: {message}"}]

    try:
        response = get_client().chat.completions.create(
            model=config.MODEL_NAME,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            max_tokens=config.MAX_TOKENS,
        )
        response_time = round(time.time() - start_time, 2)
        tokens_used = response.usage.total_tokens if response.usage else None
        msg = response.choices[0].message

        if msg.tool_calls:
            tool_call = msg.tool_calls[0]
            args = json.loads(tool_call.function.arguments)
            if tool_call.function.name == "escalate_to_support":
                reply = (f"{args['message']}\n\n📞 Contact Tabby support at "
                         f"{config.SUPPORT_EMAIL} or through the app.")
                response_type = "escalate"
            else:
                reply = args["answer"]
                response_type = "answer"
        else:
            reply = msg.content
            response_type = "answer"

        log_interaction(message, response_type, reply, response_time, tokens_used)
        return {
            "reply": reply,
            "escalated": response_type == "escalate",
            "response_type": response_type,
            "sources": sources,
            "response_time": response_time,
            "tokens_used": tokens_used,
        }

    except Exception as e:
        response_time = round(time.time() - start_time, 2)
        reply = ("Sorry, I'm having trouble answering right now. Please try again in a moment, "
                 f"or contact support at {config.SUPPORT_EMAIL}.")
        log_interaction(message, "error", str(e), response_time, None)
        return {
            "reply": reply,
            "escalated": False,
            "response_type": "error",
            "sources": [],
            "response_time": response_time,
            "tokens_used": None,
        }