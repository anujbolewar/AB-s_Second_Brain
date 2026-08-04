#!/usr/bin/env python3
"""
generate_matrix_graphs.py - Generate professional matrix charts from #skill tags.

Scans the vault (default: demo_vault/) for `#skill:<name>[:<level>]` tags,
computes a score per skill (mean level), and renders four charts into
docs/assets/matrix/:

  bar.svg                  - horizontal bar of skill scores
  heatmap.svg              - skills x proficiency-bucket heatmap
  radar.svg                - top-8 skills radar profile
  corpus_similarity.svg    - pairwise cosine similarity between notes

All charts use matplotlib and are deterministic (fixed seed, sorted inputs).
"""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
VAULT = ROOT / "demo_vault"
OUT_DIR = ROOT / "docs" / "assets" / "matrix"
SKILL_RE = re.compile(r"#skill:([A-Za-z0-9_+.-]+)(?::(\d+))?")

ACCENT = "#d4d4d4"
ACCENT_DARK = "#8a8a8a"
PALETTE = ["#e8e8e8", "#b0b0b0", "#8a8a8a", "#666666", "#d4d4d4", "#9a9a9a"]
BG = "#000000"
FG = "#e0e0e0"
MUTED = "#8a8a8a"


def scan_vault(vault: Path) -> dict[str, dict]:
    """Return skill -> {count, total, score} aggregated across the vault."""
    agg = defaultdict(lambda: {"count": 0, "total": 0})
    for md in vault.rglob("*.md"):
        try:
            text = md.read_text(errors="ignore")
        except Exception:
            continue
        for m in SKILL_RE.finditer(text):
            skill = m.group(1)
            level = int(m.group(2)) if m.group(2) else 1
            agg[skill]["count"] += 1
            agg[skill]["total"] += level
    for skill, d in agg.items():
        d["score"] = round(d["total"] / d["count"], 2)
    return dict(sorted(agg.items(), key=lambda kv: (-kv[1]["score"], kv[0])))


def _style(ax):
    ax.set_facecolor(BG)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.grid(axis="x", linestyle="--", alpha=0.25, color=MUTED)
    ax.tick_params(labelsize=9, colors=FG)
    ax.title.set_color(FG)
    ax.xaxis.label.set_color(FG)
    ax.yaxis.label.set_color(FG)


def bar_chart(data: dict, out: Path):
    names = list(data.keys())
    scores = [data[n]["score"] for n in names]
    fig, ax = plt.subplots(figsize=(8, max(3, 0.4 * len(names))),
                           facecolor=BG)
    ax.barh(names, scores, color=ACCENT, alpha=0.9)
    ax.set_xlim(0, 5)
    ax.set_xlabel("Mean proficiency (0–5)")
    ax.set_title("Skill Proficiency Matrix")
    _style(ax)
    for y, v in enumerate(scores):
        ax.text(v + 0.08, y, f"{v:.2f}", va="center", fontsize=8, color=MUTED)
    fig.tight_layout()
    fig.savefig(out, format="svg", facecolor=BG)
    plt.close(fig)


def heatmap(data: dict, out: Path):
    names = list(data.keys())
    scores = np.array([data[n]["score"] for n in names]).reshape(-1, 1)
    fig, ax = plt.subplots(figsize=(3.2, max(3, 0.42 * len(names))),
                           facecolor=BG)
    im = ax.imshow(scores, cmap="Greys", aspect="auto", vmin=0, vmax=5)
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names, fontsize=8, color=FG)
    ax.set_xticks([0])
    ax.set_xticklabels(["Score"], fontsize=9, color=FG)
    ax.set_title("Skills × Proficiency", color=FG)
    ax.set_facecolor(BG)
    for y, v in enumerate(scores[:, 0]):
        ax.text(0, y, f"{v:.1f}", ha="center", va="center",
                color="white" if v > 2.5 else "#ccc", fontsize=8)
    cbar = fig.colorbar(im, fraction=0.046, pad=0.04)
    cbar.ax.tick_params(colors=FG)
    fig.tight_layout()
    fig.savefig(out, format="svg", facecolor=BG)
    plt.close(fig)


def radar_chart(data: dict, out: Path):
    top = list(data.items())[:8]
    names = [n for n, _ in top]
    scores = [d["score"] for _, d in top]
    angles = np.linspace(0, 2 * np.pi, len(names), endpoint=False).tolist()
    scores += scores[:1]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(6, 6), facecolor=BG,
                           subplot_kw=dict(polar=True))
    ax.plot(angles, scores, color=ACCENT, linewidth=2)
    ax.fill(angles, scores, color=ACCENT, alpha=0.18)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(names, fontsize=9, color=FG)
    ax.set_ylim(0, 5)
    ax.set_yticks([1, 2, 3, 4, 5])
    ax.set_yticklabels(["1", "2", "3", "4", "5"], fontsize=8, color=MUTED)
    ax.tick_params(colors=FG)
    ax.set_title("Top-8 Skill Radar", pad=22, color=FG)
    ax.set_facecolor(BG)
    fig.tight_layout()
    fig.savefig(out, format="svg", facecolor=BG)
    plt.close(fig)


def corpus_similarity(out: Path):
    """Pairwise cosine similarity between notes based on their skill vectors."""
    files = {}
    for md in VAULT.rglob("*.md"):
        vec = defaultdict(float)
        try:
            text = md.read_text(errors="ignore")
        except Exception:
            continue
        for m in SKILL_RE.finditer(text):
            level = int(m.group(2)) if m.group(2) else 1
            vec[m.group(1)] += level
        files[md.name] = vec

    names = sorted(files)
    n = len(names)
    mat = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            a, b = files[names[i]], files[names[j]]
            common = set(a) | set(b)
            dot = sum(a.get(k, 0) * b.get(k, 0) for k in common)
            ma = sum(v * v for v in a.values()) ** 0.5
            mb = sum(v * v for v in b.values()) ** 0.5
            mat[i, j] = dot / (ma * mb) if ma and mb else 0.0

    fig, ax = plt.subplots(figsize=(7, 6), facecolor=BG)
    im = ax.imshow(mat, cmap="Greys", vmin=0, vmax=1)
    ax.set_xticks(range(n))
    ax.set_xticklabels(names, rotation=45, ha="right", fontsize=7, color=FG)
    ax.set_yticks(range(n))
    ax.set_yticklabels(names, fontsize=7, color=FG)
    ax.set_title("Corpus Similarity Matrix", color=FG)
    ax.set_facecolor(BG)
    ax.tick_params(colors=FG)
    for i in range(n):
        for j in range(n):
            ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=6,
                    color="white" if mat[i, j] > 0.6 else "#ccc")
    cbar = fig.colorbar(im, fraction=0.046, pad=0.04)
    cbar.ax.tick_params(colors=FG)
    fig.tight_layout()
    fig.savefig(out, format="svg", facecolor=BG)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Generate skill matrix charts")
    parser.add_argument("--vault", type=Path, default=VAULT,
                        help="Vault directory to scan (default: demo_vault/)")
    parser.add_argument("--out", type=Path, default=OUT_DIR,
                        help="Output directory for charts")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = scan_vault(args.vault)

    # Keep a committed, human-readable JSON alongside the charts.
    (ROOT / "docs" / "data" / "skill_matrix.json").write_text(
        json.dumps(data, indent=2))

    bar_chart(data, OUT_DIR / "bar.svg")
    heatmap(data, OUT_DIR / "heatmap.svg")
    radar_chart(data, OUT_DIR / "radar.svg")
    corpus_similarity(OUT_DIR / "corpus_similarity.svg")

    print(f"Skills: {len(data)}")
    print(f"Charts written to {OUT_DIR}")


if __name__ == "__main__":
    main()
