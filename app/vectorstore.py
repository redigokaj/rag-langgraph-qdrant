"""
STEP 1 — The vector database (Qdrant).

Qdrant runs here in *local mode*: `QdrantClient(path=...)` stores everything in a folder,
no Docker/server needed. For production you would run the Qdrant server and use
`QdrantClient(url="http://localhost:6333")` — the rest of the code stays the same.

Embeddings: we hand Qdrant plain text wrapped in `models.Document(text, model)` and the
client turns it into a vector with FastEmbed (a local ONNX model). Same model for
documents and queries, so their vectors are comparable.

Note: in local mode only ONE process can open the folder at a time (a file lock).
Don't run `ingest` while the agent is running.
"""
import atexit
from functools import lru_cache

from qdrant_client import QdrantClient, models

from app.config import COLLECTION, EMBEDDING_MODEL, QDRANT_PATH


@lru_cache
def get_client() -> QdrantClient:
    client = QdrantClient(path=QDRANT_PATH)
    atexit.register(client.close)   # release the file lock cleanly when Python exits
    return client


def reset_collection() -> None:
    """Delete and recreate the collection (cosine similarity, vector size from the model)."""
    client = get_client()
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        COLLECTION,
        vectors_config=models.VectorParams(
            size=client.get_embedding_size(EMBEDDING_MODEL),   # 384 for bge-small
            distance=models.Distance.COSINE,
        ),
    )


def add_chunks(chunks: list[dict]) -> None:
    """Each chunk = {"text": ..., "source": ..., "section": ...}. The text gets embedded."""
    points = [
        models.PointStruct(
            id=i,
            vector=models.Document(text=c["text"], model=EMBEDDING_MODEL),
            payload=c,   # payload = metadata stored next to the vector (returned on search)
        )
        for i, c in enumerate(chunks)
    ]
    get_client().upsert(COLLECTION, points=points)


def search(query: str, k: int = 4) -> list[dict]:
    """Semantic search: returns the k chunks whose meaning is closest to the query."""
    client = get_client()
    if not client.collection_exists(COLLECTION):
        raise RuntimeError("Collection not found. Run: uv run python -m app.ingest")
    hits = client.query_points(
        COLLECTION,
        query=models.Document(text=query, model=EMBEDDING_MODEL),
        limit=k,
        with_payload=True,
    ).points
    return [{**h.payload, "score": round(h.score, 3)} for h in hits]   # score: 1.0 = identical


def count() -> int:
    client = get_client()
    return client.count(COLLECTION).count if client.collection_exists(COLLECTION) else 0
