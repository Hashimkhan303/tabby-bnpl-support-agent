import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app import config, db
from app.agent import answer_question

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("bnpl_api")

limiter = Limiter(key_func=get_remote_address)

MAX_HISTORY_MESSAGES = 10


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not config.get_api_key():
        raise RuntimeError("GROQ_API_KEY is missing. Add it to your .env file.")
    try:
        db.init_db()
        logger.info("database ready")
    except Exception as e:
        logger.error("database unavailable at startup | %s", type(e).__name__)
    logger.info("startup check passed | model=%s", config.MODEL_NAME)
    yield


app = FastAPI(title="BNPL Support Agent API", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: str | None = Field(default=None, max_length=100)


class ChatResponse(BaseModel):
    reply: str
    escalated: bool
    sources: list[int]
    conversation_id: str
    response_time: float | None = None
    tokens_used: int | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
@limiter.limit("20/minute")
def chat(request: Request, req: ChatRequest):
    conversation_id = req.conversation_id or str(uuid.uuid4())

    try:
        history = db.get_conversation(conversation_id)[-MAX_HISTORY_MESSAGES:]
    except Exception as e:
        logger.error("could not load history | %s", type(e).__name__)
        history = []

    logger.info("chat request | conversation=%s | message_length=%d | history_messages=%d",
                conversation_id[:8], len(req.message), len(history))

    result = answer_question(req.message, history)

    if result["response_type"] == "error":
        logger.error("agent failed | response_time=%ss", result["response_time"])
        raise HTTPException(
            status_code=503,
            detail="The assistant is temporarily unavailable. Please try again shortly.",
        )

    try:
        db.save_message(conversation_id, "user", req.message)
        db.save_message(conversation_id, "assistant", result["reply"])
    except Exception as e:
        logger.error("could not save messages | %s", type(e).__name__)

    logger.info("chat ok | type=%s | time=%ss | tokens=%s",
                result["response_type"], result["response_time"], result["tokens_used"])
    return {**result, "conversation_id": conversation_id}