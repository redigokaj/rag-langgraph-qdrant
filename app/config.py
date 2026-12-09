"""
Configuration: every setting comes from `.env` (see `.env.example`), with sensible defaults.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_DIR / ".env")

# --- Groq (LLM) ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
# Model that drives the agent: it must support tool calling.
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
# Model used *inside* the llm_reasoning tool (a "thinking" model works best here).
REASONING_MODEL = os.getenv("REASONING_MODEL", "openai/gpt-oss-120b")

# --- Qdrant (vector DB, local "embedded" mode: no server, just a folder on disk) ---
# Keep it OFF the /app bind mount: Qdrant local mode stores data in SQLite, which
# corrupts on a macOS -> Docker bind mount. The DB is a rebuildable cache anyway.
QDRANT_PATH = os.getenv("QDRANT_PATH", str(Path.home() / ".rag-langgraph-qdrant" / "qdrant_data"))
COLLECTION = os.getenv("QDRANT_COLLECTION", "lorem_knowledge")
# Small, fast embedding model, runs locally on CPU through FastEmbed (downloaded once).
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")

# --- Agent ---
MAX_STEPS = int(os.getenv("MAX_STEPS", "6"))   # max LLM "think -> act" rounds (per question)
# How many earlier question/answer pairs of a conversation are sent to the LLM.
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "10"))
DATA_DIR = PROJECT_DIR / "data"
