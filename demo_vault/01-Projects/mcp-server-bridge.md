---
title: MCP Server Bridge
status: active
tags: [mcp, claude]
related: []
---

# MCP Server Bridge

Expose the ChromaDB index to Claude Desktop over the Model Context Protocol.

#skill:MCP:5
#skill:Python:4
#skill:ClaudeDesktop:3

## How it works
- `chroma-mcp 0.2.6` runs as a FastMCP server over a stdio transport.
- No exposed ports and no HTTP overhead; Claude manages the subprocess directly.
- The system prompt enforces a retrieval-first protocol: query the database and
  cite specific chunk similarity scores before relying on pre-trained weights.

## Notes
Retrieval-first prompting reduces hallucination because the model must ground
every claim in an indexed chunk with a measurable similarity score.
