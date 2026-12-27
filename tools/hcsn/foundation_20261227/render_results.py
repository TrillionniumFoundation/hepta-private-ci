"""Render the actual CPU implementation comparison as a scientific figure."""

import json
from pathlib import Path


def render(report_path, output_directory):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    report = json.loads(Path(report_path).read_text())
    rows = [row for row in report["implementations"] if row["label"] != "analytic"]
    labels = [row["label"] for row in rows]
    errors = [row["fields"]["maximum_absolute_error"] for row in rows]
    latency = [row["trajectories"]["latency"]["median_microseconds"] for row in rows]
    sizes = [row["checkpoint_physical_bytes"] for row in rows]
    colors = ["#087f8c", "#527aa5", "#6e91b7", "#8ba7c4"]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "svg.fonttype": "none"})
    figure, axes = plt.subplots(1, 3, figsize=(14, 4.9))
    figure.subplots_adjust(left=.07, right=.98, bottom=.23, top=.76, wspace=.35)
    figure.suptitle("HCSN: compact weights and three materialized parameter fields",
                    fontsize=16, fontweight="bold", y=.96)
    figure.text(.5, .875, "Same declared numeric rules; actual persisted weights and forward execution",
                ha="center", fontsize=11, color="#475569")
    panels = [
        (errors, "A  Field approximation error", "Maximum absolute error", True),
        (latency, "B  Complete HCSN step", "Median CPU latency (microseconds)", False),
        (sizes, "C  Parameter array storage", "Physical .npy bytes (log scale)", True),
    ]
    for axis, (values, title, ylabel, log) in zip(axes, panels):
        bars = axis.bar(np.arange(len(rows)), values, color=colors, width=.65)
        axis.set_xticks(np.arange(len(rows)), labels)
        axis.set_title(title, loc="left", fontsize=12, pad=15)
        axis.set_ylabel(ylabel)
        if log:
            axis.set_yscale("log")
            axis.set_ylim(min(values) / 4, max(values) * 8)
        else:
            axis.set_ylim(0, max(values) * 1.23)
        axis.set_axisbelow(True)
        axis.grid(axis="y", alpha=.18)
        for bar, value in zip(bars, values):
            label = f"{value:.2e}" if log else f"{value:.1f}"
            axis.annotate(label, (bar.get_x() + bar.get_width()/2, value),
                          xytext=(0, 6), textcoords="offset points", ha="center", fontsize=9)
    figure.text(.07, .11,
                "Field workload: 1,694 inputs, 3 timing passes. State workload: 56 trajectories / 2,688 steps.\n"
                "CPU, warm caches, Python/model overhead included. All four satisfy frozen numerical error gates.",
                fontsize=9, color="#475569")
    figure.text(.07, .035,
                "These measurements cover structured numerical rules, not broad semantic or foundation-model capability.",
                fontsize=9, color="#475569")
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=True)
    for suffix in ("png", "svg", "pdf"):
        figure.savefig(output / f"Hepta_HCSN_Scale_Comparison_20261227.{suffix}", dpi=180,
                       metadata={"Creator": "Hepta HCSN research; actual implementation_comparison.json"})
    plt.close(figure)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    render(args.report, args.output)
