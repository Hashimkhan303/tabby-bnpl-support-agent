import logging

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.agent import answer_question

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("bnpl_api")

app = FastAPI(title="BNPL Support Agent API")


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[Message] = []


class ChatResponse(BaseModel):
    reply: str
    escalated: bool
    sources: list[int]
    response_time: float | None = None
    tokens_used: int | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    history = [m.model_dump() for m in req.history]
    logger.info("chat request | message_length=%d | history_messages=%d",
                len(req.message), len(history))

    result = answer_question(req.message, history)

    if result["response_type"] == "error":
        logger.error("agent failed | response_time=%ss", result["response_time"])
        raise HTTPException(
            status_code=503,
            detail="The assistant is temporarily unavailable. Please try again shortly.",
        )

    logger.info("chat ok | type=%s | time=%ss | tokens=%s",
                result["response_type"], result["response_time"], result["tokens_used"])
    return result