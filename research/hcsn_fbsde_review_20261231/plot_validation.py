"""Render the recorded control tradeoff; does not run a model or fit data."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    here = Path(__file__).resolve().parent
    record = json.loads((here / "CONTROLLED_BELIEF_RESULTS.json").read_text())
    arrays = np.load(here / record["arrays"]["filename"], allow_pickle=False)
    data = arrays["interior_rate_1024"]
    rows = record["fixed_rate_comparisons"]
    colors = ["#69788a", "#087f8c", "#bc6c25", "#6953a4"]
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "font.family": "DejaVu Sans"})
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.8), constrained_layout=True)
    ax[0].plot(data[:, 0], data[:, 1], color=colors[1], lw=2.4,
               label="Semi-analytic optimum")
    ax[0].plot(data[::32, 0], data[::32, 2], "o", color="#203b5a",
               fillstyle="none", markersize=4, label="Independent CTMC (1024 grid)")
    ax[0].plot(data[:, 0], np.maximum(data[:, 0], 1-data[:, 0]),
               "--", color=colors[0], lw=1.4, label="Stop immediately")
    ax[0].set(xlabel="Prior probability", ylabel="Expected net value",
               title="A. Value on the declared observation model", xlim=(0, 1))
    ax[0].grid(alpha=.16)
    ax[0].legend(loc="lower right", frameon=False, fontsize=9)
    for row, color in zip(rows, colors, strict=True):
        value = row["at_half"]
        x, y = value["expected_time"], value["value"]
        rate = row["rate"]
        ax[1].scatter(x, y, s=95 if rate == .5 else 65, color=color, zorder=3)
        label = f"u = {rate:g}" + (" (optimal)" if rate == .5 else "")
        ax[1].annotate(label, (x, y), xytext=(7, 9), textcoords="offset points",
                       fontsize=10, color=color)
    ax[1].set(xlabel="Expected physical stopping time", ylabel="Expected net value",
               title="B. Higher value can require more time", xlim=(-.3, 12),
               ylim=(.60, .78))
    ax[1].grid(alpha=.16)
    fig.suptitle("Controlled HCSN belief: independent validation and cost-time tradeoff",
                 fontsize=14, fontweight="bold")
    fig.savefig(here / "CONTROLLED_BELIEF_VALIDATION.png", dpi=180)
    fig.savefig(here / "CONTROLLED_BELIEF_VALIDATION.svg")
    plt.close(fig)
    print("Rendered recorded results; no new scientific execution")


if __name__ == "__main__":
    main()
