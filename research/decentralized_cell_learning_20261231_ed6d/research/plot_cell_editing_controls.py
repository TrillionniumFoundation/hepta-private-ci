"""Render the retained fixed-feature controls without additional experiments."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


root = Path(__file__).resolve().parent
data = json.loads((root / "cell_editing_math_controls.json").read_text())
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.3), gridspec_kw={"width_ratios": [1.15, 1]})
colors = ["#176B87", "#DA8B43", "#7754A0"]
metrics = [
    ("central_test_mse", "Merged statistics / pooled solve"),
    ("uniform_local_weight_average_test_mse", "Uniform local-weight average"),
    ("sample_count_local_weight_average_test_mse", "Count-weighted local average"),
]
for index, (metric, label) in enumerate(metrics):
    means, low, high = [], [], []
    for mode in ["iid", "disjoint_feature_support"]:
        summary = data["distributed_controls"][mode]["summary"][metric]
        means.append(summary["mean"])
        low.append(summary["mean"] - summary["min"])
        high.append(summary["max"] - summary["mean"])
    x = np.arange(2) + (index - 1) * 0.23
    axes[0].bar(x, means, width=0.21, label=label, color=colors[index], alpha=0.92)
    axes[0].errorbar(x, means, yerr=[low, high], fmt="none", ecolor="#263343", capsize=3, lw=1)
axes[0].set_yscale("log")
axes[0].set_xticks([0, 1], ["IID shards", "Disjoint feature support"])
axes[0].set_ylabel("Synthetic test MSE (log scale)")
axes[0].set_title("A. Coordinate-aligned aggregation", loc="left", fontweight="bold")
axes[0].legend(frameon=False, fontsize=8.4, loc="upper left")
axes[0].grid(axis="y", alpha=0.15)
axes[0].set_ylim(1e-6, 5)

rows = data["protected_subspace_controls"]["capacity_sweep"]
rank = [row["protected_rank"] for row in rows]
residual = [row["relative_edit_residual_frobenius"] for row in rows]
axes[1].plot(rank, residual, marker="o", color="#176B87", lw=2)
axes[1].set_yscale("log")
axes[1].set_xticks(rank)
axes[1].set_ylim(5e-12, 4)
axes[1].set_xlabel("Protected rank in a 16-dimensional feature space")
axes[1].set_ylabel("Relative new-edit residual (log scale)")
axes[1].set_title("B. Preserved space consumes edit capacity", loc="left", fontweight="bold")
axes[1].grid(alpha=0.15)
axes[1].annotate("6 new keys, 4 free dimensions\nResidual = 0.333", xy=(12, residual[3]),
                 xytext=(5.5, 0.002), arrowprops={"arrowstyle": "->", "color": "#516170"}, fontsize=9)
axes[1].annotate("Full protection\nUpdate = 0", xy=(16, residual[4]), xytext=(11.4, 1e-6),
                 arrowprops={"arrowstyle": "->", "color": "#516170"}, fontsize=9)
fig.suptitle("Analytic Cell editing: what the controlled experiment establishes", x=0.06,
             ha="left", fontsize=15, fontweight="bold")
fig.text(0.06, 0.02,
         "A: 32 seeds per distribution; bars = means, whiskers = observed min/max.  B: one fixed-key capacity control.\n"
         "Fixed-feature mathematical controls only; no teacher, BP, network, HIA speed or production measurements.",
         fontsize=8.6, color="#44505D")
fig.tight_layout(rect=(0.035, 0.1, 0.99, 0.92), w_pad=3)
fig.savefig(root / "Hepta_Cell_Editing_Controls_20261231.png", dpi=180, facecolor="white")
fig.savefig(root / "Hepta_Cell_Editing_Controls_20261231.svg", facecolor="white")
