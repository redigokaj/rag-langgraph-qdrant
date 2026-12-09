# Agentic RAG with LangGraph, Qdrant and Groq

Agentic RAG: a **LangGraph** agent with a local **Qdrant** vector DB and **Groq** LLMs,
answering questions about a fictional F1 parts company (Lorem Car Motors).

<p align="center">
  <img src="docs/screenshots/demo-framed.png" alt="Agent Lab web UI answering a question with Wikipedia and company-knowledge tool calls" width="900">
</p>

**Requirements:** Python 3.12+, uv, Node.js 20.19+ / 22.12+, a Groq API key.

## Setup

```bash
uv sync
cp .env.example .env                 # then set GROQ_API_KEY=gsk_...
uv run python -m app.ingest          # load data/*.md into Qdrant
```

## Run

**CLI**
```bash
uv run python -m app.main            # interactive
```

**Web UI (dev)**
```bash
uv run python -m app.api                          # terminal 1: backend on :8000
cd frontend && npm install && npm run dev         # terminal 2: frontend on :5173
```
Open http://localhost:5173.

**Web UI (single port)**
```bash
cd frontend && npm install && npm run build && cd ..
uv run python -m app.api
```
Open http://localhost:8000.

# Run on a custom port and host ip address
```bash
uv run uvicorn app.api:app --reload --host 0.0.0.0 --port 8888
```

## Notes

- Qdrant local mode locks its folder: don't run `app.ingest` while the API or CLI is running.
- Conversation memory is in RAM; restarting the backend clears it.
