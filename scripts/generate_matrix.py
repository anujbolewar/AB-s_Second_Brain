#!/usr/bin/env python3
"""
generate_matrix.py – Scan the vault for #skill tags and emit a JSON matrix.

The script expects the vault at ``~/Second-Brain`` (the same location used by the
original project). It writes the JSON file to ``docs/data/skill_matrix.json`` so
that the GitHub‑Pages site can load it with Chart.js.
"""

import json
import re
import os
from pathlib import Path
from collections import defaultdict

# Path to the vault – adjust if you use a different location.
VAULT = Path(os.environ.get("SECOND_BRAIN_DIR", Path.home() / "Second-Brain"))
# Output location relative to the repository root.
OUTPUT = Path("docs/data/skill_matrix.json")

# Regex for a skill tag: ``#skill:Python`` or ``#skill:Python:5``
PATTERN = re.compile(r"#skill:([A-Za-z0-9_+.-]+)(?::(\d+))?")

def main():
    agg = defaultdict(lambda: {"count": 0, "total": 0})
    for md_path in VAULT.rglob("*.md"):
        try:
            txt = md_path.read_text(errors="ignore")
        except Exception:
            continue
        for match in PATTERN.finditer(txt):
            skill = match.group(1)
            level = int(match.group(2)) if match.group(2) else 1
            agg[skill]["count"] += 1
            agg[skill]["total"] += level

    # Compute average score (0‑5) for each skill.
    for skill, data in agg.items():
        data["score"] = round(data["total"] / data["count"], 2)

    # Ensure output directory exists.
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(agg, indent=2))
    print(f"Matrix written to {OUTPUT}")

if __name__ == "__main__":
    main()
