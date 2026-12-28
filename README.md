# \# BNPL Support AI Agent
**Live API docs:** https://tabby-bnpl-support-agent.vercel.app/docs
# 

# A customer-support AI agent for a Buy Now Pay Later (BNPL) service. It answers general policy questions from a knowledge base (RAG) and escalates account-specific questions to human support.

# 

# \## Features

# \- Retrieval over a FAQ knowledge base (TF-IDF similarity)

# \- Tool calling: answer from the knowledge base, or escalate to support

# \- FastAPI backend with `/chat` and `/health`

# \- Conversation memory stored in PostgreSQL

# \- Request validation, rate limiting, structured logging

# \- Timeouts and retries on model and database calls; clean 503 errors

# \- Automated tests (pytest) with the model and database mocked

# \- Streamlit demo UI

# 

# \## Architecture

# Client -> FastAPI (`app/main.py`) -> agent (`app/agent.py`) -> LLM (Groq)

# FastAPI <-> PostgreSQL (`app/db.py`) for conversation history

# 

# \## Run locally

# 1\. Install dependencies: `pip install -r requirements.txt`

# 2\. Create a `.env` file with `GROQ\_API\_KEY=...` and `DATABASE\_URL=...`

# 3\. Start the API: `uvicorn app.main:app --reload`

# 4\. Open `http://localhost:8000/docs` and try `POST /chat`

# 

# Example request body:

# 

# ```json

# {"message": "How many installments does Tabby have?"}

# ```

# 

# Send the returned `conversation\_id` in later requests to continue the same conversation.

# 

# \## Tests

# `pip install -r requirements-dev.txt` then `python -m pytest -v`

# 

# \## Roadmap

# \- Docker and cloud deployment

# \- Larger, verified knowledge base

# \- Evaluation dataset for retrieval and answer quality

# \- Prompt-injection and permission tests

