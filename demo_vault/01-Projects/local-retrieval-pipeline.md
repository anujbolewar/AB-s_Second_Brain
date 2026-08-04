---
title: Local Retrieval Pipeline
status: active
tags: [rag, vector-search]
related: []
---

# Local Retrieval Pipeline

Building a fully local semantic search over markdown notes using ChromaDB and Ollama.

#skill:Python:5
#skill:ChromaDB:4
#skill:Ollama:4
#skill:VectorSearch:5

## Architecture decisions
- Store embeddings in a persistent ChromaDB collection backed by SQLite + HNSW.
- Use cosine similarity as the distance metric.
- Chunk markdown with 200-word windows and 20-word overlap.
- Watch the vault with inotifywait and debounce saves by 3 seconds.

## Current status
The index holds 5 notes / 12 chunks in a 1.7 MB database. Scaling strategy will
use header-aware chunking and hybrid retrieval (dense + BM25 with RRF fusion).
