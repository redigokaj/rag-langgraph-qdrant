"""
STEP 6 — HTTP API (FastAPI) for the React frontend.

    uv run python -m app.api                 # http://localhost:8000  (Swagger: /docs)

Endpoints (all under /api):
    GET  /api/health        status, chunk count, models, rate-limit status   (not limited)
    GET  /api/examples      example questions                                 (not limited)
    GET  /api/search?q=&k=  Qdrant search only, no LLM                        (not limited)
    POST /api/ask           run the agent, return answer + full trace as JSON (rate limited)
    POST /api/ask/stream    run the agent, stream events as NDJSON            (rate limited)
    POST /api/ingest        rebuild the Qdrant collection from data/          (not limited)
    DELETE /api/threads/{thread_id}   forget a conversation (reset memory)    (not limited)

Memory: send the same `thread_id` with every question of a conversation and the agent
remembers the earlier turns (see app/graph.py). Without it every question stands alone.

Only the endpoints that call Groq are rate limited: 10 calls per minute (RATE_LIMIT_PER_MINUTE).

Streaming = NDJSON ("newline-delimited JSON"): one JSON event per line, sent as soon as
the agent produces it, so the browser can show each tool call live.

If the React app has been built (frontend/dist), it is served at "/" as well, so a single
port is enough. During development use the Vite dev server instead (it proxies /api here).
"""
import json
import os

from fastapi import FastAPI, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import ingest, vectorstore
from app.config import GROQ_MODEL, PROJECT_DIR, REASONING_MODEL
from app.main import DEMO_QUESTIONS
from app.ratelimit import RateLimiter
from app.runner import reset_thread, stream_events

limiter = RateLimiter(limit=int(os.getenv("RATE_LIMIT_PER_MINUTE", "10")), window=60)

app = FastAPI(title="Lorem Car Motors — agentic RAG API")
app.add_middleware(               # only needed if the frontend runs on another origin without the proxy
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "Retry-After"],
)


ThreadId = Field(None, min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    thread_id: str | None = ThreadId   # conversation id: same id = the agent remembers


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "chunks": vectorstore.count(),
        "agent_model": GROQ_MODEL,
        "reasoning_model": REASONING_MODEL,
        "rate_limit": limiter.status(),
    }


@app.get("/api/examples")
def examples():
    return DEMO_QUESTIONS


@app.get("/api/search")
def search(q: str = Query(min_length=1), k: int = Query(4, ge=1, le=20)):
    return vectorstore.search(q, k=k)


# The limit is checked INSIDE the endpoints (not as a dependency) so that invalid requests,
# rejected by validation with a 422, don't use up one of the calls.

@app.post("/api/ask")
def ask(body: Question, response: Response):
    limiter.hit()                                   # raises HTTP 429 when over the limit
    response.headers.update(limiter.headers())
    events = list(stream_events(body.question, body.thread_id))
    answer = next((e["content"] for e in events if e["type"] == "answer"), "")
    return {"answer": answer, "events": events}


@app.post("/api/ask/stream")
def ask_stream(body: Question):
    limiter.hit()
    # A normal (sync) generator: FastAPI runs it in a worker thread, so the blocking
    # LLM calls don't freeze the server.
    lines = (json.dumps(ev, ensure_ascii=False) + "\n" for ev in stream_events(body.question, body.thread_id))
    return StreamingResponse(lines, media_type="application/x-ndjson",
                             headers=limiter.headers())


@app.post("/api/ingest")
def reingest():
    # Runs inside this process: Qdrant local mode allows only one process on the folder,
    # so `python -m app.ingest` cannot run while the server is up.
    ingest.main()
    return {"chunks": vectorstore.count()}


@app.delete("/api/threads/{thread_id}", status_code=204)
def delete_thread(thread_id: str = Path(max_length=100, pattern=r"^[A-Za-z0-9_-]+$")):
    reset_thread(thread_id)


DIST = PROJECT_DIR / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    # 0.0.0.0 so it is reachable from outside the Docker container
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("API_PORT", "8000")))
