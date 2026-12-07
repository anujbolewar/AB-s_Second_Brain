"""Shared indexing and retrieval core for the Second Brain.

Both the local CLI scripts and the deployed MCP server import from here so
that chunking and embedding behave identically in each. That matters: the
retrieval metrics in docs/data/eval_results.json are only meaningful if the
deployed index is built the same way the evaluated one was.
"""

__all__ = ["config", "indexer", "retriever"]
