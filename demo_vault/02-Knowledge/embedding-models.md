---
title: Embedding Models
status: permanent
tags: [embeddings, nlp]
related: []
---

# Embedding Models

Facts about embedding models used in the pipeline.

#skill:Embeddings:5
#skill:NLP:4

## mxbai-embed-large
- 1024-dimensional vectors.
- 512-token context window, so chunks are capped near 200 words.
- Runs locally via Ollama; no data leaves the machine.

## Sparse vs dense
Dense embeddings capture semantics but miss exact keyword matches. Hybrid
retrieval combines a dense index with BM25 sparse scores and fuses rankings
using Reciprocal Rank Fusion (RRF), which is more robust to score scaling.
