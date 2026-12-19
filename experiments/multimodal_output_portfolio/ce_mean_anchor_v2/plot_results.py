"""Plot retained Colab arrays; no fitting, source execution, or sampling."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


root = Path(__file__).resolve().parent
grid = np.load(root / "ce_mean_anchor_attempt1/science/results_v2/GRID.npz", allow_pickle=False)
eta = grid["eta"]
assert np.array_equal(grid["baseline_r64_regrets_budget2"], grid["baseline_r256_regrets_budget2"])
curves = [
    ("Baseline (both ridge values)", "baseline_r64", "#5b6573"),
    ("Mean anchor, ridge 1/64", "anchored_r64", "#2166ac"),
    ("Mean anchor, ridge 1/256", "anchored_r256", "#d6604d"),
]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.6), sharey=True)
for ax, right, title in zip(axes, (2.0, 0.4), ("Complete evaluated risk range", "Detail near the decision boundary")):
    for label, key, color in curves:
        regret = grid[key + "_regrets_budget2"]
        ax.plot(eta, regret, color=color, lw=1.7, label=label)
        idx = np.arange(0, 4097, 128)
        ax.scatter(eta[idx], regret[idx], color=color, s=21, zorder=4, edgecolors="white", linewidths=0.5)
    ax.set(xlim=(0, right), ylim=(-0.006, 0.27), xlabel="Risk parameter η", title=title)
    ax.grid(axis="y", alpha=0.23)
axes[0].set_ylabel("Actual decision regret, physical budget 2")
axes[0].legend(loc="upper right", frameon=False, fontsize=8.7)
axes[1].annotate("Dense grid maximum: 0.111622", xy=(0.2431640625, 0.11162194766419609),
                 xytext=(0.075, 0.145), fontsize=8.5, color="#a6382b",
                 arrowprops={"arrowstyle": "->", "color": "#a6382b", "lw": 0.8})
fig.suptitle("The mean anchor fixes zero risk but leaves a region of wrong decisions", fontsize=13, y=0.98)
fig.text(0.07, 0.015,
         "Lines join the retained 4,097 grid points. Dots show the original 33-point grid. "
         "Known terminal laws; four fixed critic fits; no media training.", fontsize=8.3, color="#444444")
fig.tight_layout(rect=(0.015, 0.065, 1, 0.94))
fig.savefig(root / "CE_MEAN_ANCHOR_REGRET.png", dpi=180)
fig.savefig(root / "CE_MEAN_ANCHOR_REGRET.svg")
print("Saved CE_MEAN_ANCHOR_REGRET.png and CE_MEAN_ANCHOR_REGRET.svg from retained arrays.")
