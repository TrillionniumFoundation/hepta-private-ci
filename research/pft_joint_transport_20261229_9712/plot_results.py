"""Plot every predefined seed/candidate from the saved HCSN observations."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path(__file__).resolve().parent
data = json.loads((folder/"hcsn_transport_results.json").read_text())
names = [c["name"] for c in data["runs"][0]["candidates"]]
labels = ["Base", "Body\nchanged", "Exact\n16 anchors", "Exact\n32 anchors",
          "Projected\n400 anchors", "Supervised\nridge refit"]
metrics = [("heldout_accuracy", "Held-out accuracy (%)", 100),
           ("heldout_delta_nll", "Mean change in NLL", 1),
           ("heldout_upper20_delta_nll", "Worst 80 / 397 mean change in NLL", 1)]
plt.rcParams.update({"font.size": 11, "axes.titlesize": 13, "axes.spines.top": False,
                     "axes.spines.right": False, "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 3, figsize=(16, 5.6))
colors = ["#195da9", "#e28324", "#16826a"]
for ax, (metric, title, scale) in zip(axes, metrics):
    values = np.array([[next(c for c in r["candidates"] if c["name"] == name)[metric]
                        for name in names] for r in data["runs"]])*scale
    x = np.arange(len(names))
    ax.bar(x, values.mean(axis=0), color="#dfe6ed", width=.66, edgecolor="#8a9aac")
    for k, (row, color) in enumerate(zip(values, colors)):
        ax.scatter(x+(k-1)*.12, row, s=38, color=color, zorder=3,
                   label="Seed "+str(data["runs"][k]["seed"]))
    ax.axhline(0, color="#657382", lw=.8)
    ax.set_xticks(x, labels, fontsize=9)
    ax.set_title(title, pad=14)
    ax.grid(axis="y", alpha=.16)
    ax.set_axisbelow(True)
    if metric == "heldout_accuracy":
        ax.set_ylim(0, 100)
axes[0].legend(frameon=False, fontsize=9, loc="lower left")
fig.suptitle("HCSN: exact anchor repair does not ensure unseen-input retention", fontsize=17, y=.99)
fig.text(.5, .04, "Original two-state law · 3 random stems · one fixed 397-example panel · all candidates reported\n"
         "Bars: mean over seeds. Points: each seed. Lower NLL changes are better. Refit has more label information; no BP comparison.",
         ha="center", va="bottom", fontsize=10, color="#465563")
fig.tight_layout(rect=(0, .15, 1, .94))
fig.savefig(folder/"hcsn_transport.png", dpi=180, facecolor="white")
fig.savefig(folder/"hcsn_transport.svg", facecolor="white")
