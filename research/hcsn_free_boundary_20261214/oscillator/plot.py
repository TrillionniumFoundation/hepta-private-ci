"""Visualize the retained frozen run; no new trajectories are integrated."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
raw = json.loads((HERE / "raw_trajectories.json").read_text())
results = json.loads((HERE / "RESULTS.json").read_text())
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6))
colors = {1.62: "#696969", 1.8: "#176c9e"}
for row, result in zip(raw, results["runs"]):
    gain, t, state = row["gain"], np.array(row["time"]), np.array(row["state"])
    label = f"g = {gain}"
    axes[0].plot(t, state[:, 0], color=colors[gain], label=label, lw=1.5)
    axes[1].plot(state[:, 0], state[:, 1], color=colors[gain], label=label, lw=1.2)
    axes[1].scatter(*result["equilibrium"], color=colors[gain], marker="x", s=55, zorder=5)
    if gain == 1.8:
        for event_time in result["upward_times"]:
            axes[0].axvline(event_time, color=colors[gain], alpha=.18, lw=.9)
axes[0].axhline(.05, color="#a36f2c", ls="--", lw=1, label="Return section d = .05")
axes[0].axhline(0, color="#c8c8c8", lw=.8)
axes[0].set(xlabel="ODE time", ylabel="Margin x", title="Fixed T = 400: 5 vs 3 upward returns")
axes[1].set(xlabel="Margin x", ylabel="Recovery h", title="Phase portraits; crosses mark equilibria")
for axis in axes.flat:
    axis.grid(alpha=.2)
    axis.legend(fontsize=8, loc="best")
fig.suptitle("Autonomous dual-channel field: both gains show finite recurring excursions", fontsize=12)
fig.text(.5, .018, "Only g = 1.8 has the repeller-based existence proof here; no unique-cycle, stability-rate, or learning claim.", ha="center", fontsize=8)
fig.tight_layout(rect=(0, .055, 1, .91))
fig.savefig(HERE / "diagnostics.png", dpi=165)
plt.close(fig)
