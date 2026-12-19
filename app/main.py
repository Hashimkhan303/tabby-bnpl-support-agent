import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app import config
from app.agent import answer_question

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("bnpl_api")

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not config.get_api_key():
        raise RuntimeError("GROQ_API_KEY is missing. Add it to your .env file.")
    logger.info("startup check passed | model=%s", config.MODEL_NAME)
    yield


app = FastAPI(title="BNPL Support Agent API", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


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
@limiter.limit("5/minute")
def chat(request: Request, req: ChatRequest):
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