"""Plot only retained v3 Colab grid data; no fits or sampling."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root = Path(__file__).resolve().parent
grid = np.load(root / "ce_moment_anchor_attempt1/science/results_v3/GRID.npz", allow_pickle=False)
eta = grid["eta"]
curves = [
    ("Mean only, ridge 1/64", "mean_r64", "#2166ac", "-"),
    ("Mean only, ridge 1/256", "mean_r256", "#d6604d", "-"),
    ("Mean + variance, ridge 1/64", "moment_r64", "#1b7837", "--"),
    ("Mean + variance, ridge 1/256", "moment_r256", "#762a83", "--"),
]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.7))
for label, key, color, style in curves:
    values = grid[key + "_regrets_budget2"]
    axes[0].plot(eta, values, label=label, color=color, ls=style, lw=1.6)
    if key.startswith("moment_"):
        axes[1].plot(eta, values, label=label, color=color, ls=style, lw=1.6)
        positive = values > 0
        axes[1].scatter(eta[positive], values[positive], color=color, s=23, edgecolors="white", linewidths=.5, zorder=4)
axes[0].set(xlim=(0, 2), ylim=(-.004, .24), title="All four fits over the evaluated risk range")
axes[0].legend(loc="upper right", frameon=False, fontsize=8.5)
axes[1].set(xlim=(.1645, .1705), ylim=(-.00012, .0057), title="Remaining regret after variance anchoring")
axes[1].legend(loc="upper left", frameon=False, fontsize=8.0)
axes[1].ticklabel_format(axis="x", style="plain", useOffset=False)
for ax in axes:
    ax.set_xlabel("Risk parameter η")
    ax.set_ylabel("Actual decision regret, physical budget 2")
    ax.grid(axis="y", alpha=.23)
fig.suptitle("Variance anchoring sharply reduces regret; the dense grid still finds errors", fontsize=13, y=.98)
fig.text(.065, .016,
         "Retained 4,097-point grid. Right-hand dots mark 5 and 7 wrong decisions. "
         "The original 33-point grid reports zero regret for both moment fits. No refitting.", fontsize=8.2, color="#444444")
fig.tight_layout(rect=(.01, .065, 1, .94))
fig.savefig(root / "CE_MOMENT_ANCHOR_REGRET.png", dpi=180)
fig.savefig(root / "CE_MOMENT_ANCHOR_REGRET.svg")
print("Saved v3 PNG and SVG from retained grid only.")
