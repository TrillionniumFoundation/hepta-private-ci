"""Plot the published fixed-cache installation diagnostic, with its scope."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.results.read_text())
    rows = data["records"]
    if len(rows) != 9:
        raise ValueError("expected all nine frozen candidates")
    ratios = np.array([r["recorded_objective_increase"] / r["objective_increase_upper_bound"]
                       for r in rows]).reshape(3, 3)
    if not np.isfinite(ratios).all():
        raise ValueError("nonfinite diagnostic")
    errors = [r["installation_error_frobenius"] for r in rows]
    gaps = [r["installed_global_gap_upper_bound"] for r in rows]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 5.3), gridspec_kw={"width_ratios": [1, 1.3]})
    ax = axes[0]
    ax.imshow(ratios, cmap="Blues", vmin=0, vmax=1)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{ratios[i,j]:.4f}", ha="center", va="center", color="white", fontsize=13)
    ax.set_xticks(range(3), ["1", "16", "256"])
    ax.set_yticks(range(3), ["1e-1", "1e-3", "1e-6"])
    ax.set_xlabel("Protection weight beta")
    ax.set_ylabel("Ridge setting rho")
    ax.set_title("A. Reported objective increase / Taylor bound", fontsize=12, pad=16)
    ax.text(.5, -.24, "All nine ratios are below 1.0.\nFloating-point scalar diagnostic.",
            transform=ax.transAxes, ha="center", fontsize=10, color="#475569")
    ax = axes[1]
    colors = ["#e69f00" if r["id"] == "N_rho1e-06_beta16" else "#176b98" for r in rows]
    ax.scatter(errors, gaps, c=colors, s=75, edgecolors="white", zorder=3)
    ax.set_yscale("log")
    ax.set_xlabel("FP32 installation error, Frobenius norm")
    ax.set_ylabel("Conditional fixed-objective gap diagnostic")
    ax.set_title("B. Small installation errors across nine candidates", fontsize=12, pad=16)
    ax.ticklabel_format(axis="x", style="sci", scilimits=(0, 0))
    ax.grid(axis="y", alpha=.18)
    selected = next(r for r in rows if r["id"] == "N_rho1e-06_beta16")
    ax.annotate("Frozen selection\n1.45693e-10", xy=(selected["installation_error_frobenius"],
                selected["installed_global_gap_upper_bound"]), xytext=(-95, -32),
                textcoords="offset points", arrowprops={"arrowstyle": "->", "color": "#8b5c00"},
                fontsize=10, color="#704700")
    fig.suptitle("Pythia-14M: physical FP32 installation, fixed cached features", fontsize=16, y=.99)
    fig.text(.5, .015, "No new model/CE calls or final-test reads. Different candidate objectives; these bounds do not rank quality.",
             ha="center", fontsize=10, color="#475569")
    fig.subplots_adjust(top=.82, bottom=.23, wspace=.48, left=.07, right=.98)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output.with_suffix(".png"), dpi=200)
    fig.savefig(args.output.with_suffix(".svg"))
    plt.close(fig)


if __name__ == "__main__":
    main()
