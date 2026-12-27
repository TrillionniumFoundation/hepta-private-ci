"""Visualize the retained inverse run without repeating numerical science."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    root = Path(__file__).resolve().parent
    result = json.loads((root / "results/run_v1/results.json").read_text())
    records = result["records"]
    recovery = [row for row in records if row["name"].startswith("recovery_")]
    noise = [row for row in records if row["name"].startswith("noise_")]
    if len(recovery) != 80 or len(noise) != 4:
        raise ValueError("the complete frozen panel is required")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none"})
    figure, axes = plt.subplots(1, 3, figsize=(14.6, 4.8))
    errors = np.max([row["absolute_errors"] for row in recovery], axis=1)
    axes[0].semilogy(np.arange(80), np.maximum(errors, 1e-17), ".", color="#315F8D", markersize=6)
    axes[0].axhline(2e-9, color="#AD5933", linestyle="--", label="Frozen 2e-9 threshold")
    axes[0].set(title="Four physical parameters recovered", xlabel="Frozen case index",
                ylabel="Maximum absolute parameter error")
    axes[0].legend(frameon=False, fontsize=8)
    parameters = np.asarray([row["parameters"] for row in recovery])
    color = axes[1].scatter(parameters[:, 0] / (parameters[:, 1] * np.sqrt(0.5)),
                           [row["condition_number_2"] for row in recovery],
                           c=parameters[:, 2], cmap="viridis", s=25)
    axes[1].set_yscale("log")
    axes[1].set(title="Invertibility has a conditioning cost", xlabel="Initial margin / diffusion / sqrt(T)",
                ylabel="Raw-coordinate Jacobian condition number")
    figure.colorbar(color, ax=axes[1], label="Refractory time r", fraction=0.05, pad=0.03)
    distributions = [np.max([item["absolute_errors"] for item in row["outcomes"] if item["accepted"]], axis=1)
                     for row in noise]
    axes[2].boxplot(distributions, tick_labels=["A\n1e-8", "A\n1e-6", "B\n1e-8", "B\n1e-6"],
                    showfliers=True, patch_artist=True,
                    boxprops={"facecolor": "#CCDCE8"}, medianprops={"color": "#A5522B"})
    axes[2].set_yscale("log")
    axes[2].set(title="All 400 noisy observations retained", xlabel="Working point / observation noise std",
                ylabel="Maximum absolute parameter error")
    for axis in axes:
        axis.grid(axis="y", alpha=0.17)
        axis.set_axisbelow(True)
    figure.suptitle("A direct four-channel inverse on the finite-horizon two-event domain", fontsize=14)
    figure.text(0.5, 0.02, "T=0.5, known reset=0.17, zero relative drift, known point-mass initial form\n"
                "80 recovery cases; 16 inverse-Jacobian cases; four 100-draw noise panels. No label-only learning claim.",
                ha="center", fontsize=9, color="#444444")
    figure.tight_layout(rect=(0, 0.10, 1, 0.92))
    figure.savefig(root / "identification.png", dpi=180)
    figure.savefig(root / "identification.svg")
    plt.close(figure)


if __name__ == "__main__":
    main()
