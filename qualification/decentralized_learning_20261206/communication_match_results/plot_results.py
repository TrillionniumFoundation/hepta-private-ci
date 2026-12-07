"""Plot descriptive means from the complete stored analysis, without inference."""

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(sys.argv[1])
rows = json.loads((root / "FRESH_ANALYSIS.json").read_text())["rows"]
labels = {"stride1_frozen_head": "Stride-1 baseline head reused",
          "budget_frozen_head": "Baseline head matched to stride",
          "budget_program16": "Program cache + matched head",
          "budget_random16": "Random cache + matched head",
          "budget_adjoint16": "Adjoint cache + matched head"}
colors = ["#444444", "#999999", "#0067b1", "#dd7a00", "#8e44ad"]
fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True)
for ax, distribution in zip(axes, ("id", "ood"), strict=True):
    for (arm, label), color in zip(labels.items(), colors, strict=True):
        group = [r for r in rows if r["distribution"] == distribution and r["arm"] == arm]
        ax.plot([r["stride"] for r in group], [r["mse"] for r in group], marker="o", color=color,
                label=label, linestyle="--" if arm == "stride1_frozen_head" else "-")
    ax.set_xscale("log", base=2); ax.set_yscale("log")
    ax.set_xticks([1, 2, 4, 8], ["1\n960 B", "2\n480 B", "4\n240 B", "8\n120 B"])
    ax.set_xlabel("Message stride / logical payload per episode")
    ax.set_title("ID" if distribution == "id" else "OOD: 1.5x content amplitude")
    ax.grid(True, which="both", alpha=.2)
axes[0].set_ylabel("Mean fresh MSE across 6 templates")
handles, legend_labels = axes[0].get_legend_handles_labels()
fig.legend(handles, legend_labels, loc="lower center", ncol=2, bbox_to_anchor=(.5, -.08), frameon=False)
fig.suptitle("Communication matching repairs head mismatch; stride 8 still degrades")
fig.tight_layout(rect=(0, .07, 1, .94))
fig.savefig(root / "communication_tradeoff.png", dpi=180, bbox_inches="tight")
fig.savefig(root / "communication_tradeoff.svg", bbox_inches="tight")
