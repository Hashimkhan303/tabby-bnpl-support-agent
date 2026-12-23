import pytest
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def fake_answer(message, history):
    return {
        "reply": "Tabby offers 4 interest-free installments.",
        "escalated": False,
        "response_type": "answer",
        "sources": [1, 2, 3],
        "response_time": 0.1,
        "tokens_used": 100,
    }


def fake_agent_error(message, history):
    return {
        "reply": "Sorry, something went wrong.",
        "escalated": False,
        "response_type": "error",
        "sources": [],
        "response_time": 0.1,
        "tokens_used": None,
    }


@pytest.fixture(autouse=True)
def fake_services(monkeypatch):
    # Tests never call the real model or the real database
    monkeypatch.setattr(main, "answer_question", fake_answer)
    monkeypatch.setattr(main.db, "get_conversation", lambda cid: [])
    monkeypatch.setattr(main.db, "save_message", lambda cid, role, content: None)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_chat_returns_answer_and_new_conversation_id():
    r = client.post("/chat", json={"message": "How many installments?"})
    assert r.status_code == 200
    body = r.json()
    assert "4" in body["reply"]
    assert body["escalated"] is False
    assert body["conversation_id"]


def test_chat_keeps_given_conversation_id():
    r = client.post("/chat", json={"message": "Hi", "conversation_id": "abc-123"})
    assert r.status_code == 200
    assert r.json()["conversation_id"] == "abc-123"


def test_empty_message_rejected():
    r = client.post("/chat", json={"message": ""})
    assert r.status_code == 422


def test_too_long_message_rejected():
    r = client.post("/chat", json={"message": "x" * 1001})
    assert r.status_code == 422


def test_agent_error_returns_503(monkeypatch):
    monkeypatch.setattr(main, "answer_question", fake_agent_error)
    r = client.post("/chat", json={"message": "Hi"})
    assert r.status_code == 503


def test_answer_survives_database_read_failure(monkeypatch):
    def broken(cid):
        raise RuntimeError("db down")

    monkeypatch.setattr(main.db, "get_conversation", broken)
    r = client.post("/chat", json={"message": "Hi"})
    assert r.status_code == 200


def test_answer_survives_database_save_failure(monkeypatch):
    def broken(cid, role, content):
        raise RuntimeError("db down")

    monkeypatch.setattr(main.db, "save_message", broken)
    r = client.post("/chat", json={"message": "Hi"})
    assert r.status_code == 200