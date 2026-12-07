#!/usr/bin/env python3
"""retrieve.py - Query the Second Brain index semantically.

Usage:
  python scripts/retrieve.py "your query here"
  python scripts/retrieve.py "your query here" --top 10
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from secondbrain.retriever import IndexUnavailable, search

PREVIEW_LEN = 400


def main() -> int:
    parser = argparse.ArgumentParser(description="Query your Second Brain")
    parser.add_argument("query", nargs="+", help="Search query (quoted or unquoted)")
    parser.add_argument("--top", "-n", type=int, default=5, help="Number of results (default: 5)")
    args = parser.parse_args()

    query = " ".join(args.query)

    try:
        hits = search(query, top_k=args.top)
    except IndexUnavailable as exc:
        print(f"ERROR: {exc}")
        return 1

    print(f'Results for: "{query}"\n')
    print("=" * 60)
    for hit in hits:
        preview = hit.text[:PREVIEW_LEN].replace("\n", " ")
        if len(hit.text) > PREVIEW_LEN:
            preview += "..."
        print(f"[{hit.rank}] {hit.source}  (chunk #{hit.chunk_index})  similarity={hit.similarity:.3f}")
        print(f"    {preview}\n")
    print("=" * 60)
    print(f"Top {len(hits)} results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
