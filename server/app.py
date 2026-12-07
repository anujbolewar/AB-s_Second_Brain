"""Remote MCP server for the Second Brain.

The local-first design bridges Claude Desktop to ChromaDB over a stdio pipe.
A pipe cannot cross a network, so for remote access this exposes the same
retrieval surface over MCP's Streamable HTTP transport instead, guarded by a
bearer token.

Endpoints:
  GET  /healthz  unauthenticated liveness probe for the load balancer
  *    /mcp      the MCP endpoint, bearer token required
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# Make the sibling src/ package importable when run directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import uvicorn
from mcp.server.mcpserver import MCPServer

from secondbrain import config, indexer, retriever, sync

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("secondbrain.server")

AUTH_TOKEN = os.environ.get("SECOND_BRAIN_TOKEN", "")
SYNC_INTERVAL = int(os.environ.get("SECOND_BRAIN_SYNC_INTERVAL", "900"))
S3_BUCKET = os.environ.get("SECOND_BRAIN_S3_BUCKET", "")
MAX_TOP_K = int(os.environ.get("SECOND_BRAIN_MAX_TOP_K", "25"))
SNIPPET_CHARS = int(os.environ.get("SECOND_BRAIN_SNIPPET_CHARS", "1200"))

_index_lock = asyncio.Lock()


async def sync_and_index() -> dict:
    """Pull the vault from S3, then reindex if anything changed."""
    async with _index_lock:
        result: dict = {}
        if S3_BUCKET:
            sync_report = await asyncio.to_thread(sync.pull_vault)
            result["sync"] = sync_report.as_dict()
            if not sync_report.changed:
                log.info("vault unchanged, skipping reindex")
                result["indexed"] = False
                return result
        index_report = await asyncio.to_thread(indexer.index_vault, None, None, None, False)
        result["index"] = index_report.as_dict()
        result["indexed"] = True
        return result


async def _sync_loop() -> None:
    """Background replacement for the inotify watcher."""
    while True:
        try:
            outcome = await sync_and_index()
            log.info("scheduled sync complete: %s", json.dumps(outcome))
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("scheduled sync failed; will retry next interval")
        await asyncio.sleep(SYNC_INTERVAL)


@asynccontextmanager
async def lifespan(_server: MCPServer):
    task: asyncio.Task | None = None
    if S3_BUCKET and SYNC_INTERVAL > 0:
        task = asyncio.create_task(_sync_loop())
        log.info("vault sync loop started (every %ss from s3://%s)", SYNC_INTERVAL, S3_BUCKET)
    else:
        log.info("vault sync loop disabled (no SECOND_BRAIN_S3_BUCKET)")
    try:
        yield {}
    finally:
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


mcp = MCPServer(
    name="second-brain",
    title="Second Brain",
    version="1.0.0",
    instructions=(
        "Semantic search over the user's personal Obsidian vault. Use "
        "search_notes to answer questions about their own notes, projects, "
        "decisions and past debugging sessions. Always cite the returned "
        "source path and similarity score so the user can verify the answer "
        "against the original note."
    ),
    lifespan=lifespan,
)


@mcp.tool(
    name="search_notes",
    title="Search notes",
    description=(
        "Semantically search the vault and return the most relevant chunks, "
        "each with its source file path and cosine similarity score."
    ),
)
async def search_notes(query: str, top_k: int = 5) -> dict:
    top_k = max(1, min(top_k, MAX_TOP_K))
    try:
        hits = await asyncio.to_thread(retriever.search, query, top_k)
    except retriever.IndexUnavailable as exc:
        return {"error": str(exc), "results": []}

    results = []
    for hit in hits:
        payload = hit.as_dict()
        if len(payload["text"]) > SNIPPET_CHARS:
            payload["text"] = payload["text"][:SNIPPET_CHARS] + "..."
            payload["truncated"] = True
        results.append(payload)
    return {"query": query, "count": len(results), "results": results}


@mcp.tool(
    name="list_sources",
    title="List indexed notes",
    description="List every note currently in the index, with its chunk count.",
)
async def list_sources() -> dict:
    sources = await asyncio.to_thread(retriever.list_sources)
    return {"count": len(sources), "sources": sources}


@mcp.tool(
    name="index_stats",
    title="Index statistics",
    description="Report index size, embedding model and configured paths.",
)
async def index_stats() -> dict:
    return await asyncio.to_thread(retriever.stats)


@mcp.tool(
    name="reindex",
    title="Reindex the vault",
    description=(
        "Pull the latest vault from S3 and reindex it immediately, instead "
        "of waiting for the scheduled sync. Use after saving a note you want "
        "searchable right away."
    ),
)
async def reindex() -> dict:
    return await sync_and_index()


class BearerAuth:
    """Raw ASGI middleware.

    Raw rather than BaseHTTPMiddleware because the MCP transport streams
    responses, which BaseHTTPMiddleware buffers badly.
    """

    def __init__(self, app, token: str) -> None:
        self.app = app
        self.token = token

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path in ("/healthz", "/health"):
            await self._json(send, 200, {"status": "ok"})
            return

        if not self._authorized(scope):
            await self._json(
                send,
                401,
                {"error": "unauthorized"},
                headers=[(b"www-authenticate", b'Bearer realm="second-brain"')],
            )
            return

        await self.app(scope, receive, send)

    def _authorized(self, scope) -> bool:
        if not self.token:
            # Fail closed: an unset token must never mean "allow everyone".
            return False
        for key, value in scope.get("headers", []):
            if key == b"authorization":
                presented = value.decode("latin-1", "ignore")
                scheme, _, credential = presented.partition(" ")
                if scheme.lower() != "bearer":
                    return False
                return secrets.compare_digest(credential.strip(), self.token)
        return False

    @staticmethod
    async def _json(send, status: int, body: dict, headers=None) -> None:
        payload = json.dumps(body).encode()
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode()),
                    *(headers or []),
                ],
            }
        )
        await send({"type": "http.response.body", "body": payload})


def build_app():
    if not AUTH_TOKEN:
        log.error(
            "SECOND_BRAIN_TOKEN is not set. Refusing to start: without it the "
            "vault would be readable by anyone who finds this URL."
        )
        raise SystemExit(1)
    inner = mcp.streamable_http_app(host="0.0.0.0")
    return BearerAuth(inner, AUTH_TOKEN)


if __name__ == "__main__":
    uvicorn.run(
        build_app(),
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "8080")),
        log_level=os.environ.get("LOG_LEVEL", "info").lower(),
    )
