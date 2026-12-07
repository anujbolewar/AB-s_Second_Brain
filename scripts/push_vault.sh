#!/usr/bin/env bash
# push_vault.sh - Mirror the local markdown vault into the S3 bucket that the
# deployed MCP server reads from.
#
# This is the point at which your notes leave your machine. Only .md files are
# uploaded; the Chroma index, Obsidian config and everything else stays local.
#
# Usage:
#   SECOND_BRAIN_S3_BUCKET=my-bucket bash scripts/push_vault.sh
#   SECOND_BRAIN_S3_BUCKET=my-bucket bash scripts/push_vault.sh --dry-run

set -euo pipefail

VAULT_DIR="${SECOND_BRAIN_DIR:-$HOME/Second-Brain}"
BUCKET="${SECOND_BRAIN_S3_BUCKET:-}"
PREFIX="${SECOND_BRAIN_S3_PREFIX:-vault/}"

if [[ -z "$BUCKET" ]]; then
    echo "[ERROR] SECOND_BRAIN_S3_BUCKET is not set." >&2
    exit 1
fi

if [[ ! -d "$VAULT_DIR" ]]; then
    echo "[ERROR] Vault directory not found: $VAULT_DIR" >&2
    exit 1
fi

echo "Vault  : $VAULT_DIR"
echo "Target : s3://$BUCKET/$PREFIX"
echo ""

# --delete so notes removed locally are removed remotely, which lets the
# server garbage collect their chunks on the next index pass.
aws s3 sync "$VAULT_DIR" "s3://$BUCKET/$PREFIX" \
    --exclude "*" \
    --include "*.md" \
    --exclude ".indexes/*" \
    --exclude ".obsidian/*" \
    --exclude "embeddings/*" \
    --exclude ".git/*" \
    --delete \
    "$@"

echo ""
echo "Done. The server picks this up on its next scheduled sync, or"
echo "immediately if you ask Claude to run the 'reindex' tool."
