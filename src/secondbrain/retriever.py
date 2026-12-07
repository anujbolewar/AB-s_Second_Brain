"""Semantic retrieval over the indexed vault."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import ollama

from . import config
from .indexer import get_collection


class IndexUnavailable(RuntimeError):
    """Raised when the collection is missing or empty."""


@dataclass
class Hit:
    rank: int
    source: str
    chunk_index: int
    similarity: float
    text: str

    def as_dict(self) -> dict:
        return {
            "rank": self.rank,
            "source": self.source,
            "chunk_index": self.chunk_index,
            "similarity": round(self.similarity, 4),
            "text": self.text,
        }


def embed_query(text: str) -> list[float]:
    return ollama.embeddings(model=config.EMBED_MODEL, prompt=text)["embedding"]


def search(query: str, top_k: int = 5, chroma_dir: Path | None = None) -> list[Hit]:
    """Return the top_k most semantically similar chunks for a query."""
    collection = get_collection(chroma_dir)

    count = collection.count()
    if count == 0:
        raise IndexUnavailable(
            "The index is empty. Run an index pass before querying."
        )

    results = collection.query(
        query_embeddings=[embed_query(query)],
        n_results=min(top_k, count),
        include=["documents", "metadatas", "distances"],
    )

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    hits: list[Hit] = []
    for rank, (document, meta, distance) in enumerate(
        zip(documents, metadatas, distances), start=1
    ):
        hits.append(
            Hit(
                rank=rank,
                source=str(meta.get("source", "unknown")),
                chunk_index=int(meta.get("chunk_index", 0)),
                # Chroma is configured for cosine distance.
                similarity=1.0 - float(distance),
                text=document,
            )
        )
    return hits


def list_sources(chroma_dir: Path | None = None) -> list[dict]:
    """Every distinct source file in the index, with its chunk count."""
    collection = get_collection(chroma_dir)
    stored = collection.get(include=["metadatas"])
    counts: dict[str, int] = {}
    for meta in stored["metadatas"]:
        source = str(meta.get("source", "unknown"))
        counts[source] = counts.get(source, 0) + 1
    return [
        {"source": source, "chunks": chunks}
        for source, chunks in sorted(counts.items())
    ]


def stats(chroma_dir: Path | None = None) -> dict:
    collection = get_collection(chroma_dir)
    return {
        "collection": config.COLLECTION,
        "chunks": collection.count(),
        "embed_model": config.EMBED_MODEL,
        "vault_dir": str(config.VAULT_DIR),
        "chroma_dir": str(chroma_dir or config.CHROMA_DIR),
    }
