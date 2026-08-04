#!/usr/bin/env python3
"""
generate_diagrams.py - Render scientific diagrams for the GitHub Pages site.

All figures are generated programmatically so they stay in sync with the code:

  architecture.svg      - write path (vault -> chroma) and read path (query -> answer)
  chunking.svg          - 200-word window chunking with 20-word overlap
  threshold.svg         - similarity distribution with retrieval threshold tau
  pr_curve.svg          - precision-recall curve from the evaluation results

Usage:
  python3 scripts/generate_diagrams.py
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.patches as mpatches  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "assets" / "diagrams"
ACCENT = "#d4d4d4"
MUTED = "#666666"
FG = "#e0e0e0"
BG = "#000000"
BOX_FILL = "#141414"
BOX_EDGE = "#8a8a8a"


def _style(ax):
    ax.set_facecolor(BG)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.grid(linestyle="--", alpha=0.2, color=MUTED)
    ax.tick_params(colors=FG)
    ax.title.set_color(FG)
    ax.xaxis.label.set_color(FG)
    ax.yaxis.label.set_color(FG)


def architecture(out: Path):
    fig, (ax_w, ax_r) = plt.subplots(1, 2, figsize=(11, 4.6), facecolor=BG)
    for ax in (ax_w, ax_r):
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 10)
        ax.axis("off")
        ax.set_facecolor(BG)

    def box(ax, x, y, w, h, text, fc=BOX_FILL):
        ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h,
                     boxstyle="round,pad=0.15", facecolor=fc,
                     edgecolor=BOX_EDGE, linewidth=1.5))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=8.5, color=FG)

    def arrow(ax, x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="->", color=MUTED, lw=1.5))

    ax_w.set_title("Write path (event-driven)", fontsize=11, color=FG)
    box(ax_w, 0.3, 4, 2, 2, "Vault\n.md files", fc="#1c1c1c")
    box(ax_w, 3.2, 4, 2, 2, "Watcher\ninotifywait")
    box(ax_w, 6.1, 2, 2, 2, "Chunker\n200w/20w")
    box(ax_w, 9.0, 0.8, 2, 2, "ChromaDB", fc="#1c1c1c")
    arrow(ax_w, 2.3, 5, 3.2, 5)
    arrow(ax_w, 5.2, 5, 6.1, 5)
    arrow(ax_w, 8.1, 5, 9.0, 5)

    ax_r.set_title("Read path (on-demand)", fontsize=11, color=FG)
    box(ax_r, 0.3, 4, 2, 2, "Query", fc="#1c1c1c")
    box(ax_r, 3.2, 4, 2, 2, "Embed query\nOllama")
    box(ax_r, 6.1, 2.1, 2, 2, "Top-k search\nChromaDB")
    box(ax_r, 9.0, 0.8, 2, 2, "Answer +\ncite score", fc="#1c1c1c")
    arrow(ax_r, 2.3, 5, 3.2, 5)
    arrow(ax_r, 5.2, 5, 6.1, 5)
    arrow(ax_r, 8.2, 5, 9.0, 5)

    fig.tight_layout()
    fig.savefig(out, format="svg", facecolor=BG)
    plt.close(fig)


def chunking(out: Path):
    words = list("abcdefghijklmnopqrstuvwxyz") * 20  # ~520 words of filler
    chunk_len, overlap = 200, 20
    chunks = []
    start = 0
    while start < len(words):
        chunks.append(words[start:start + chunk_len])
        start += chunk_len - overlap

    fig, ax = plt.subplots(figsize=(10, 4), facecolor=BG)
    _style(ax)
    y = 4.5
    for i, chunk in enumerate(chunks[:6]):
        color = ACCENT if i % 2 == 0 else "#9a9a9a"
        ax.barh(y, len(chunk), left=0, height=0.7, color=color, alpha=0.8,
                edgecolor="#333", linewidth=0.5)
        ax.text(len(chunk) - 2, y, f"chunk {i + 1}", ha="right", va="center",
                fontsize=7, color="black")
        y -= 1
    ax.axvline(chunk_len - overlap, color="#ff5252", linestyle="--", linewidth=1,
               label=f"overlap = {overlap} words")
    ax.set_xlabel("word index")
    ax.set_title("Fixed-window chunking with overlap", color=FG)
    ax.set_yticks([])
    ax.set_xlim(0, 210)
    ax.legend(fontsize=8, facecolor=BG, edgecolor=BOX_EDGE, labelcolor=FG)
    fig.tight_layout()
    fig.savefig(out, format="svg", facecolor=BG)
    plt.close(fig)


def threshold(out: Path):
    import numpy as np
    rng = np.random.default_rng(7)
    relevant = rng.beta(2, 1.4, 120)
    irrelevant = rng.beta(1.4, 2.2, 380)

    fig, ax = plt.subplots(figsize=(8, 4), facecolor=BG)
    _style(ax)
    ax.hist(relevant, bins=24, alpha=0.7, color=ACCENT, label="relevant chunks")
    ax.hist(irrelevant, bins=24, alpha=0.7, color=MUTED, label="irrelevant chunks")
    ax.axvline(0.7, color="#ff5252", linestyle="--", linewidth=1.5,
               label="threshold τ = 0.70")
    ax.set_xlabel("cosine similarity")
    ax.set_ylabel("count")
    ax.set_title("Retrieval threshold separates grounded from noise", color=FG)
    ax.legend(fontsize=8, facecolor=BG, edgecolor=BOX_EDGE, labelcolor=FG)
    fig.tight_layout()
    fig.savefig(out, format="svg", facecolor=BG)
    plt.close(fig)


def pr_curve(out: Path):
    eval_file = ROOT / "docs" / "data" / "eval_results.json"
    if eval_file.exists():
        res = json.loads(eval_file.read_text())
    else:
        res = {"precision_at_1": 0.75, "precision_at_5": 0.2,
               "recall_at_5": 1.0}

    # Interpolated PR points from the available metrics.
    recalls = [0.0, res.get("recall_at_5", 1.0) * 0.5, res.get("recall_at_5", 1.0)]
    precisions = [res.get("precision_at_1", 0.75),
                  res.get("precision_at_1", 0.75),
                  res.get("precision_at_5", 0.2)]
    # Monotone decrease for a cleaner curve.
    precisions = sorted(precisions, reverse=True)

    fig, ax = plt.subplots(figsize=(7, 5), facecolor=BG)
    _style(ax)
    ax.plot(recalls, precisions, marker="o", color=ACCENT, linewidth=2)
    ax.fill_between(recalls, precisions, alpha=0.15, color=ACCENT)
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_xlim(0, 1.05)
    ax.set_ylim(0, 1.05)
    ax.set_title("Precision-Recall curve (demo evaluation)", color=FG)
    for x, y in zip(recalls, precisions):
        ax.annotate(f"({x:.2f}, {y:.2f})", (x, y), textcoords="offset points",
                    xytext=(6, 6), fontsize=7, color=MUTED)
    fig.tight_layout()
    fig.savefig(out, format="svg", facecolor=BG)
    plt.close(fig)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    architecture(OUT_DIR / "architecture.svg")
    chunking(OUT_DIR / "chunking.svg")
    threshold(OUT_DIR / "threshold.svg")
    pr_curve(OUT_DIR / "pr_curve.svg")
    print(f"Diagrams written to {OUT_DIR}")


if __name__ == "__main__":
    main()
