"""Plot saved paired T4 measurements without evaluating either operator."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    root = Path(__file__).resolve().parent
    source = root.parent / "native/factorized_v1_artifacts/factorized_results.json"
    report = json.loads(source.read_text())
    cases = [record for record in report["records"] if record["name"].startswith("timing_")]
    if len(cases) != 6 or not all(record["passed"] for record in cases):
        raise ValueError("the complete frozen six-case timing panel is required")
    labels = ["N=" + row["name"].split("_")[1] + "\nB=" + row["name"].split("_")[2] for row in cases]
    positions = np.arange(len(cases))
    colors = {"dense": "#355D91", "factorized": "#D36B31"}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none"})
    figure, axes = plt.subplots(1, 3, figsize=(15.2, 4.6))
    for axis, field, title in zip(axes[:2], ("incremental_peak_bytes", "peak_allocated_bytes"),
                                  ("Increment above each measured baseline", "Absolute allocated peak")):
        for offset, method, name in ((-0.19, "dense", "Dense"), (0.19, "factorized", "Shared kernel")):
            values = [np.median([arm[field] for arm in row["records"][method]]) / 2**20 for row in cases]
            axis.bar(positions + offset, values, width=0.36, color=colors[method], label=name)
        axis.set_yscale("log")
        axis.set_ylim(1, 1200)
        axis.set_ylabel("Allocated memory (MiB, log scale)")
        axis.set_title(title)
        axis.set_xticks(positions, labels)
        axis.grid(axis="y", alpha=0.18)
        axis.set_axisbelow(True)
    axes[0].legend(frameon=False, loc="upper left")
    axis = axes[2]
    for position, row in zip(positions, cases):
        values = row["paired_dense_over_factorized"]
        if len(values) != 7:
            raise ValueError("seven saved pairs per case are required")
        axis.scatter(position + np.linspace(-0.15, 0.15, 7), values, s=20,
                     color="#7F8B98", alpha=0.75, zorder=2)
        axis.plot([position - 0.22, position + 0.22], [np.median(values)] * 2,
                  color="#8C3F26", linewidth=2.5, zorder=3)
    axis.axhline(1, color="#333333", linestyle="--", linewidth=1)
    axis.set_xticks(positions, labels)
    axis.set_ylabel("Dense / shared-kernel paired duration")
    axis.set_title("Full guarded forward + backward")
    axis.grid(axis="y", alpha=0.18)
    figure.suptitle("Shared-kernel factorization: lower graph memory; similar measured time", fontsize=14)
    figure.text(0.5, 0.02, "Tesla T4 · FP64 · two cells · 128 nodes · 2 warmups + 7 alternating pairs per case\n"
                "Memory bars: medians of saved arm measurements. Time: every pair and its median. No new science execution.",
                ha="center", fontsize=9, color="#444444")
    figure.tight_layout(rect=(0, 0.10, 1, 0.92))
    figure.savefig(root / "factorized_resources.png", dpi=180)
    figure.savefig(root / "factorized_resources.svg")
    plt.close(figure)


if __name__ == "__main__":
    main()
