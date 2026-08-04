---
title: Cosine Similarity Fundamentals
status: permanent
tags: [math, retrieval]
related: []
---

# Cosine Similarity Fundamentals

The distance metric behind the vector store.

#skill:Mathematics:4
#skill:VectorSearch:4

## Definition
Given two vectors a and b, cosine similarity is the cosine of the angle between them:

    sim(a, b) = (a · b) / (||a|| * ||b|)

- A value of 1 means identical direction; 0 means orthogonal.
- ChromaDB stores this as cosine *distance*; the scripts convert it with
  similarity = 1 - distance.
- The semantic-link script averages per-file chunk vectors, then computes
  pairwise cosine similarity to decide whether to inject Obsidian wikilinks.
