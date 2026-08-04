#!/usr/bin/env python3
"""
evaluate_retrieval.py - Evaluate retrieval quality on a golden query set.

A lightweight, dependency-free evaluator. Each golden query maps to the set of
source files that are considered relevant. Retrieval is scored with a simple
lexical overlap ranker so the demo runs without Ollama/ChromaDB installed.

Metrics produced (and written to docs/data/eval_results.json):

  Precision@1, Precision@5, Recall@5, MRR, NDCG@5, MAP, Faithfulness

Faithfulness is a proxy: the share of queries whose top result is a relevant
source (i.e. how often a grounded answer is possible).

Usage:
  python3 scripts/evaluate_retrieval.py
"""

import json
import math
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VAULT = ROOT / "demo_vault"
OUT = ROOT / "docs" / "data" / "eval_results.json"
K = 5

# Golden queries -> relevant source files (basename).
GOLDEN = {
    "what vector database is used": ["local-retrieval-pipeline.md"],
    "how does the watcher debounce saves": ["local-retrieval-pipeline.md"],
    "mcp transport for claude": ["mcp-server-bridge.md"],
    "embedding model dimension": ["embedding-models.md"],
    "cosine similarity formula": ["cosine-similarity.md"],
    "install inotifywait": ["setup-debug-log.md"],
    "systemd ollama autostart": ["setup-debug-log.md"],
    "semantic wikilink threshold": ["2026-08-04.md"],
}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def load_corpus() -> dict[str, str]:
    docs = {}
    for md in VAULT.rglob("*.md"):
        docs[md.name] = md.read_text(errors="ignore")
    return docs


def build_index(corpus: dict[str, str]):
    doc_freq = defaultdict(int)
    doc_tokens = {}
    for name, text in corpus.items():
        t = tokens(text)
        doc_tokens[name] = t
        for w in set(t):
            doc_freq[w] += 1
    return doc_tokens, doc_freq


def rank_query(q_tokens: list[str], doc_tokens: dict, doc_freq: dict,
               corpus: dict[str, str]) -> list[str]:
    """Rank docs by TF-IDF cosine similarity (no numpy required)."""
    n_docs = len(corpus)
    scores = {}
    for name, t in doc_tokens.items():
        tf = defaultdict(int)
        for w in t:
            tf[w] += 1
        q_bag = defaultdict(int)
        for w in q_tokens:
            q_bag[w] += 1
        s = 0.0
        for w, qc in q_bag.items():
            if w not in tf or doc_freq.get(w, 0) == 0:
                continue
            idf = math.log(1 + n_docs / doc_freq[w])
            s += (qc * tf[w]) * idf * idf
        scores[name] = s
    return [n for n, _ in sorted(scores.items(), key=lambda kv: -kv[1])]


def dcg(rels: list[int]) -> float:
    return sum(r / math.log2(i + 2) for i, r in enumerate(rels))


def evaluate():
    corpus = load_corpus()
    doc_tokens, doc_freq = build_index(corpus)

    queries = list(GOLDEN)
    prec1, prec5, recall5, mrr, ndcg5, map_scores, faithful = [], [], [], [], [], [], []

    for q in queries:
        q_tokens = tokens(q)
        ranked = rank_query(q_tokens, doc_tokens, doc_freq, corpus)
        relevant = set(GOLDEN[q])

        hits = [doc for doc in ranked if doc in relevant]
        p1 = 1.0 if hits and ranked[0] in relevant else 0.0
        p5 = len([d for d in ranked[:K] if d in relevant]) / K
        r5 = len([d for d in ranked[:K] if d in relevant]) / len(relevant)
        first = next((i for i, d in enumerate(ranked, 1) if d in relevant), None)
        mrr_q = 1.0 / first if first else 0.0
        rels = [1 if d in relevant else 0 for d in ranked[:K]]
        ndcg_q = dcg(rels) / dcg(sorted(rels, reverse=True)) if any(rels) else 0.0
        ap = 0.0
        n_hit = 0
        for i, d in enumerate(ranked, 1):
            if d in relevant:
                n_hit += 1
                ap += n_hit / i
        ap = ap / len(relevant) if relevant else 0.0

        prec1.append(p1)
        prec5.append(p5)
        recall5.append(r5)
        mrr.append(mrr_q)
        ndcg5.append(ndcg_q)
        map_scores.append(ap)
        faithful.append(1.0 if p1 else 0.0)

    n = len(queries)
    results = {
        "precision_at_1": sum(prec1) / n,
        "precision_at_5": sum(prec5) / n,
        "recall_at_5": sum(recall5) / n,
        "mrr": sum(mrr) / n,
        "ndcg_at_5": sum(ndcg5) / n,
        "map": sum(map_scores) / n,
        "faithfulness": sum(faithful) / n,
        "queries": n,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2))
    for k, v in results.items():
        print(f"{k:16s} {v if isinstance(v, int) else round(v, 4)}")


if __name__ == "__main__":
    evaluate()
