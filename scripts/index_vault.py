#!/usr/bin/env python3
"""index_vault.py - Index the markdown vault into a local ChromaDB collection.

Usage:
  python scripts/index_vault.py
  SECOND_BRAIN_DIR=/path/to/vault python scripts/index_vault.py

The indexing logic lives in src/secondbrain/indexer.py so that the local CLI
and the deployed MCP server build the index identically.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from secondbrain.indexer import index_vault


if __name__ == "__main__":
    report = index_vault()
    sys.exit(1 if report.embed_errors else 0)
