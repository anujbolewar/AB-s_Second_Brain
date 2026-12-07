"""Chunk, embed and index a markdown vault into ChromaDB.

Differences from the original scripts/index_vault.py:
  * chunk existence is checked in one batched lookup per file instead of one
    round-trip per chunk;
  * embeddings are requested in batches rather than one call per chunk;
  * chunks whose source file (or whose position in that file) no longer
    exists are garbage collected, so deletes and edits no longer leave
    orphans behind.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Iterator

import chromadb
import ollama

from . import config


@dataclass(frozen=True)
class Chunk:
    text: str
    source: str
    chunk_index: int
    word_count: int

    @property
    def id(self) -> str:
        raw = f"{self.source}::{self.chunk_index}::{self.text[:64]}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]


@dataclass
class IndexReport:
    files_processed: int = 0
    files_skipped: int = 0
    chunks_added: int = 0
    chunks_unchanged: int = 0
    chunks_deleted: int = 0
    embed_errors: int = 0
    collection_size: int = 0
    finished_at: str = ""

    def as_dict(self) -> dict:
        return {
            "files_processed": self.files_processed,
            "files_skipped": self.files_skipped,
            "chunks_added": self.chunks_added,
            "chunks_unchanged": self.chunks_unchanged,
            "chunks_deleted": self.chunks_deleted,
            "embed_errors": self.embed_errors,
            "collection_size": self.collection_size,
            "finished_at": self.finished_at,
        }


def extract_frontmatter(content: str) -> tuple[dict[str, str], str]:
    """Strip YAML frontmatter, returning (metadata, body)."""
    meta: dict[str, str] = {}
    if content.startswith("---"):
        end = content.find("---", 3)
        if end != -1:
            for line in content[3:end].strip().splitlines():
                if ":" in line:
                    key, _, value = line.partition(":")
                    meta[key.strip()] = value.strip().strip('"')
            return meta, content[end + 3 :].strip()
    return meta, content


def chunk_text(text: str, source_path: str) -> list[Chunk]:
    """Split text into overlapping word-based chunks."""
    words = text.split()
    chunks: list[Chunk] = []
    start = 0
    index = 0
    while start < len(words):
        end = min(start + config.CHUNK_WORDS, len(words))
        piece = words[start:end]
        chunks.append(
            Chunk(
                text=" ".join(piece),
                source=source_path,
                chunk_index=index,
                word_count=len(piece),
            )
        )
        index += 1
        if end == len(words):
            break
        start = end - config.CHUNK_OVERLAP
    return chunks


def iter_markdown(vault_dir: Path) -> Iterator[Path]:
    """Yield every .md file under the vault, pruning housekeeping dirs."""
    for root, dirs, files in os.walk(vault_dir):
        dirs[:] = [d for d in dirs if d not in config.SKIP_DIRS]
        for name in sorted(files):
            if name.endswith(".md"):
                yield Path(root) / name


def embed_batch(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts, falling back to one-at-a-time if needed."""
    try:
        response = ollama.embed(model=config.EMBED_MODEL, input=texts)
        embeddings = response["embeddings"]
        if len(embeddings) == len(texts):
            return embeddings
    except Exception:
        pass
    return [ollama.embeddings(model=config.EMBED_MODEL, prompt=t)["embedding"] for t in texts]


def _batched(items: list, size: int) -> Iterator[list]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def get_collection(chroma_dir: Path | None = None):
    """Open (or create) the persistent collection."""
    directory = chroma_dir or config.CHROMA_DIR
    directory.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(directory))
    return client.get_or_create_collection(
        name=config.COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )


def _existing_ids(collection, ids: list[str]) -> set[str]:
    """One batched lookup instead of a round-trip per chunk."""
    if not ids:
        return set()
    found: set[str] = set()
    for batch in _batched(ids, 500):
        found.update(collection.get(ids=batch, include=[])["ids"])
    return found


def _collect_garbage(collection, live_ids: set[str], report: IndexReport) -> None:
    """Delete chunks that no longer correspond to anything in the vault.

    Covers both deleted files and chunks orphaned by an edit that shortened
    or reflowed a note.
    """
    stored = collection.get(include=[])["ids"]
    stale = [cid for cid in stored if cid not in live_ids]
    for batch in _batched(stale, 500):
        collection.delete(ids=batch)
    report.chunks_deleted = len(stale)


def index_vault(
    vault_dir: Path | None = None,
    chroma_dir: Path | None = None,
    log: Iterable | None = None,
    verbose: bool = True,
) -> IndexReport:
    """Index every markdown file in the vault. Returns a summary report."""
    vault = vault_dir or config.VAULT_DIR
    collection = get_collection(chroma_dir)
    report = IndexReport()

    def emit(message: str) -> None:
        if verbose:
            print(message, flush=True)

    emit(f"Indexing vault : {vault}")
    emit(f"Chroma         : {chroma_dir or config.CHROMA_DIR}")
    emit(f"Embedding model: {config.EMBED_MODEL}\n")

    if not vault.exists():
        raise FileNotFoundError(f"Vault directory does not exist: {vault}")

    live_ids: set[str] = set()

    for md_path in iter_markdown(vault):
        rel_path = str(md_path.relative_to(vault))
        try:
            content = md_path.read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            emit(f"  SKIP (read error) {rel_path}: {exc}")
            report.files_skipped += 1
            continue

        _, body = extract_frontmatter(content)
        if not body.strip():
            report.files_skipped += 1
            continue

        chunks = chunk_text(body, rel_path)
        live_ids.update(c.id for c in chunks)

        present = _existing_ids(collection, [c.id for c in chunks])
        missing = [c for c in chunks if c.id not in present]
        report.chunks_unchanged += len(chunks) - len(missing)

        for batch in _batched(missing, config.EMBED_BATCH):
            try:
                vectors = embed_batch([c.text for c in batch])
            except Exception as exc:
                emit(f"  EMBED ERROR {rel_path}: {exc}")
                report.embed_errors += len(batch)
                continue
            collection.upsert(
                ids=[c.id for c in batch],
                embeddings=vectors,
                documents=[c.text for c in batch],
                metadatas=[
                    {
                        "source": c.source,
                        "chunk_index": c.chunk_index,
                        "word_count": c.word_count,
                    }
                    for c in batch
                ],
            )
            report.chunks_added += len(batch)

        report.files_processed += 1
        emit(f"  ok {rel_path} -> {len(chunks)} chunk(s), {len(missing)} new")

    _collect_garbage(collection, live_ids, report)

    report.collection_size = collection.count()
    report.finished_at = datetime.now(timezone.utc).isoformat()

    emit("")
    emit("=" * 52)
    emit("Index complete.")
    emit(f"  Files processed : {report.files_processed}")
    emit(f"  Files skipped   : {report.files_skipped}")
    emit(f"  Chunks added    : {report.chunks_added}")
    emit(f"  Chunks unchanged: {report.chunks_unchanged}")
    emit(f"  Chunks deleted  : {report.chunks_deleted}")
    if report.embed_errors:
        emit(f"  Embed errors    : {report.embed_errors}")
    emit(f"  Collection size : {report.collection_size}")
    emit("=" * 52)

    return report
