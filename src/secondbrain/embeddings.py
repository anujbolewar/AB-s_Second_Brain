"""Embeddings via Amazon Bedrock (Titan Text Embeddings V2).

Replaces the local Ollama model: same 1024 dimensions, so an existing Chroma
collection keeps working without a dimension mismatch.
"""
from __future__ import annotations

import json
import os

import boto3

from . import config

_client = None


def _runtime():
    global _client
    if _client is None:
        _client = boto3.client(
            "bedrock-runtime",
            region_name=os.environ.get("AWS_REGION", "ap-southeast-2"),
        )
    return _client


def embed_one(text: str) -> list[float]:
    body = json.dumps({"inputText": text[:8000], "dimensions": 1024, "normalize": True})
    response = _runtime().invoke_model(modelId=config.EMBED_MODEL, body=body)
    return json.loads(response["body"].read())["embedding"]


def embed_batch(texts: list[str]) -> list[list[float]]:
    # Titan V2 takes one input per call; the indexer already chunks in batches.
    return [embed_one(text) for text in texts]
