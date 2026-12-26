"""Render the recorded numerical findings and exact reference curves."""

import argparse
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from first_passage import delayed_renewal


def read_json(path):
    data = path.read_bytes()
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    return json.loads(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--edits", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results, edits = read_json(args.results), read_json(args.edits)
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "figure.dpi": 140})
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    colors = ["#16697A", "#E38B2C", "#875C9D"]
    times = np.linspace(.02, 4, 160)
    for drift, color in zip((-.5, 0., .35), colors):
        values = [delayed_renewal(.3, .45, drift, .4, t, .12) for t in times]
        axes[0, 0].plot(times, [v.expected_count for v in values], color=color,
                        label=rf"$\nu={drift}$")
        axes[0, 1].plot(times, [v.intensity for v in values], color=color)
    axes[0, 0].set(title="A  Repeated-event expectation", xlabel="Time",
                   ylabel=r"$\mathbb{E}[N(t)]$")
    axes[0, 0].legend(frameon=False)
    axes[0, 1].set(title="B  Smooth expected event rate", xlabel="Time",
                   ylabel=r"$d\mathbb{E}[N(t)]/dt$")
    moment = results["records"]["moment_nonclosure"]
    positions = np.array([0., 1.])
    plus = [moment["moments_plus"][2], moment["future_risk_plus"]]
    minus = [moment["moments_minus"][2], moment["future_risk_minus"]]
    axes[1, 0].bar(positions - .16, plus, width=.3, color=colors[0], label="Law +")
    axes[1, 0].bar(positions + .16, minus, width=.3, color=colors[1], label="Law -")
    axes[1, 0].set(xticks=positions, xticklabels=["Retained risk", "Future risk"],
                   ylabel="First-hit probability", ylim=(0, .5),
                   title="C  Equal retained moments, different future")
    axes[1, 0].legend(frameon=False)
    axes[1, 0].annotate(f"Gap = {moment['future_risk_difference']:.5f}",
                        (1., .44), ha="center", fontsize=10)
    sweep = [s for s in edits["angle_sweep"] if s["exact"]["status"] == "candidate"]
    angles = [s["angle_radians"] for s in sweep]
    norms = [s["exact"]["update_norm"] for s in sweep]
    axes[1, 1].loglog(angles, norms, "o-", color=colors[2], label="Qualified minimum norm")
    axes[1, 1].loglog(angles, [s["theoretical_minimum_norm"] for s in sweep],
                       "--", color="#263238", label=r"$\|R\|/|\sin\alpha|$")
    axes[1, 1].invert_xaxis()
    axes[1, 1].set(title="D  Cost of approaching protected features",
                   xlabel="Angle to protected span (radians)", ylabel="Update norm")
    axes[1, 1].legend(frameon=False, fontsize=9)
    for ax in axes.flat:
        ax.grid(alpha=.16, axis="y")
        ax.set_axisbelow(True)
    fig.suptitle("Continuous renewal flow and frozen-feature edit geometry", fontsize=16)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output)
    fig.savefig(args.output.with_suffix(".svg"))
    plt.close(fig)


if __name__ == "__main__":
    main()
