"""Environment-driven configuration.

Every value falls back to the original hardcoded local default, so an
existing local install keeps working with no environment set.
"""

import os
from pathlib import Path


def _path_env(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    return Path(raw).expanduser() if raw else default


# Where the markdown vault lives.
VAULT_DIR: Path = _path_env("SECOND_BRAIN_DIR", Path.home() / "Second-Brain")

# Where the persistent Chroma index lives. In the container this points at
# the EFS mount so the index survives task replacement.
CHROMA_DIR: Path = _path_env("SECOND_BRAIN_CHROMA_DIR", VAULT_DIR / ".indexes" / "chroma")

EMBED_MODEL: str = os.environ.get("SECOND_BRAIN_EMBED_MODEL", "amazon.titan-embed-text-v2:0")
COLLECTION: str = os.environ.get("SECOND_BRAIN_COLLECTION", "second_brain")

# Chunking. 200 words is a safe budget for Titan V2's 512-token
# context; the 20-word overlap limits how badly a split mid-paragraph hurts.
CHUNK_WORDS: int = int(os.environ.get("SECOND_BRAIN_CHUNK_WORDS", "200"))
CHUNK_OVERLAP: int = int(os.environ.get("SECOND_BRAIN_CHUNK_OVERLAP", "20"))

SKIP_DIRS: frozenset[str] = frozenset({".indexes", ".git", "embeddings", "__pycache__"})

# Batch size for embedding calls against Ollama.
EMBED_BATCH: int = int(os.environ.get("SECOND_BRAIN_EMBED_BATCH", "32"))
