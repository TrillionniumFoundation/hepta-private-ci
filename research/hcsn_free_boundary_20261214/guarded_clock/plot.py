"""Plot retained samples only; this script performs no additional integration."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
raw = json.loads((HERE / "raw_trajectories.json").read_text())
proof = json.loads((HERE / "proof.json").read_text())
floor = proof["exact_values"]["q_uniform_lower_bound"]["approximate_display_only"]
fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharex=True)
colors = {"original": "#767676", "guarded": "#1468a0"}
for row in raw:
    if row["duration"] != 100:
        continue
    t = np.asarray(row["time"])
    margin, clock = np.asarray(row["margin"]), np.asarray(row["clock"])
    for cell in range(2):
        axes[0, cell].plot(t, margin[:, cell], color=colors[row["model"]], label=row["model"], lw=1.6)
        axes[1, cell].semilogy(t, clock[:, cell], color=colors[row["model"]], label=row["model"], lw=1.6)
for cell in range(2):
    axes[0, cell].axhline(-.95, color="#ae7336", ls="--", lw=1)
    axes[0, cell].axhline(.25, color="#ae7336", ls="--", lw=1, label="inner endpoints")
    axes[0, cell].axhline(0, color="#c6c6c6", lw=.8)
    axes[0, cell].set_title(f"Cell {cell + 1}")
    axes[0, cell].set_ylabel("Margin x")
    axes[0, cell].set_ylim(-1.05, .34)
    axes[1, cell].axhline(floor, color="#ae7336", ls="--", lw=1, label="proved guarded floor")
    axes[1, cell].set_ylabel("Common clock q (log scale)")
    axes[1, cell].set_xlabel("ODE time")
    axes[1, cell].set_ylim(1e-16, 3)
    for axis in axes[:, cell]:
        axis.grid(alpha=.18)
        axis.set_xlim(0, 100)
        axis.legend(loc="best", fontsize=8)
fig.suptitle("Frozen two-cell comparison: guard prevents outer-boundary clock starvation", fontsize=12)
fig.text(.5, .012, "Retained DOP853 samples; conditional real-arithmetic floor. No task, periodic-spiking, or speed advantage established.",
         ha="center", fontsize=8)
fig.tight_layout(rect=(0, .035, 1, .95))
fig.savefig(HERE / "diagnostics.png", dpi=170)
plt.close(fig)
