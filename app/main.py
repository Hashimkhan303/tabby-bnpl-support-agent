from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.agent import answer_question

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
    return answer_question(req.message, history)