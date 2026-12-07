"""Pull the markdown vault down from S3.

The local setup watches the filesystem with inotify. That has no meaning in
a container, so the deployed server instead mirrors a private S3 bucket that
you push to from whichever machine you write notes on.

Only .md files are mirrored. Objects are re-downloaded when size or
last-modified time differs, and local files that have disappeared from the
bucket are removed, so a note deleted at your desk is deleted here too (and
then garbage collected from the index on the next pass).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import boto3

from . import config


@dataclass
class SyncReport:
    downloaded: int = 0
    unchanged: int = 0
    deleted: int = 0

    def as_dict(self) -> dict:
        return {
            "downloaded": self.downloaded,
            "unchanged": self.unchanged,
            "deleted": self.deleted,
        }

    @property
    def changed(self) -> bool:
        return bool(self.downloaded or self.deleted)


def pull_vault(
    bucket: str | None = None,
    prefix: str | None = None,
    vault_dir: Path | None = None,
) -> SyncReport:
    """Mirror s3://bucket/prefix into the local vault directory."""
    bucket = bucket or os.environ.get("SECOND_BRAIN_S3_BUCKET", "")
    if not bucket:
        raise ValueError("SECOND_BRAIN_S3_BUCKET is not set")
    prefix = (prefix if prefix is not None else os.environ.get("SECOND_BRAIN_S3_PREFIX", "vault/")).lstrip("/")
    vault = vault_dir or config.VAULT_DIR
    vault.mkdir(parents=True, exist_ok=True)

    s3 = boto3.client("s3")
    report = SyncReport()
    seen: set[Path] = set()

    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if not key.endswith(".md"):
                continue
            relative = key[len(prefix) :].lstrip("/")
            if not relative:
                continue
            destination = vault / relative

            # Refuse keys that would escape the vault directory.
            try:
                destination.resolve().relative_to(vault.resolve())
            except ValueError:
                continue

            seen.add(destination)

            if destination.exists():
                local = destination.stat()
                remote_mtime = obj["LastModified"].timestamp()
                if local.st_size == obj["Size"] and local.st_mtime >= remote_mtime:
                    report.unchanged += 1
                    continue

            destination.parent.mkdir(parents=True, exist_ok=True)
            s3.download_file(bucket, key, str(destination))
            report.downloaded += 1

    # Remove local notes that no longer exist in the bucket.
    for existing in vault.rglob("*.md"):
        if any(part in config.SKIP_DIRS for part in existing.parts):
            continue
        if existing not in seen:
            existing.unlink()
            report.deleted += 1

    return report
