"""
STEP 2 — Ingestion: Markdown files in data/ -> chunks -> Qdrant.

Chunking by *structure* (lesson learned in rag-lab):
  - each "## Section" becomes its own chunk (prose + bullet lists);
  - each Markdown TABLE ROW becomes its own chunk, written as "Header: value; Header: value".
    A chunk with 10 rows looks like every other table chunk to the embedding model,
    so a single row (one product, one person) would be hard to find.
Every chunk is prefixed with "<doc title> — <section>" so it carries its context.

Run:  uv run python -m app.ingest
"""
from app import vectorstore
from app.config import DATA_DIR


def _cells(line: str) -> list[str]:
    return [c.strip().strip("*") for c in line.strip().strip("|").split("|")]


def chunk_markdown(text: str, source: str) -> list[dict]:
    lines = text.splitlines()
    title = lines[0].lstrip("# ").strip() if lines else source
    chunks, section, prose, header = [], "", [], None

    def prefix() -> str:
        return f"{title} — {section}" if section else title

    def flush_prose():
        body = "\n".join(l for l in prose if l.strip())
        if body:
            chunks.append({"text": f"{prefix()}\n{body}", "source": source, "section": section})
        prose.clear()

    for line in lines[1:]:
        if line.startswith("## "):
            flush_prose()
            section, header = line[3:].strip(), None
        elif line.strip().startswith("|"):
            cells = _cells(line)
            if header is None:
                header = cells                                  # first row = column names
            elif set("".join(cells)) <= set("-: "):
                continue                                        # the |---|---| separator row
            else:
                row = "; ".join(f"{h}: {v}" for h, v in zip(header, cells))
                chunks.append({"text": f"{prefix()}\n{row}", "source": source,
                               "section": section, "kind": "table_row"})
        else:
            header = None if not line.strip() else header
            prose.append(line)
    flush_prose()
    return chunks


def main() -> None:
    chunks = []
    for path in sorted(DATA_DIR.glob("*.md")):
        file_chunks = chunk_markdown(path.read_text(encoding="utf-8"), path.name)
        print(f"  {path.name:30} -> {len(file_chunks):3} chunks")
        chunks += file_chunks
    print("Embedding and storing (the first run downloads the embedding model)...")
    vectorstore.reset_collection()
    vectorstore.add_chunks(chunks)
    print(f"Done: {vectorstore.count()} chunks in Qdrant.")


if __name__ == "__main__":
    main()
