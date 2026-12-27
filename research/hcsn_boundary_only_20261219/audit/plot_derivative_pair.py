"""Plot verified same-optimizer derivative measurements without dropping failed work."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def render(analysis_path, output):
    analysis = json.loads(analysis_path.read_text())
    runs = [run for run in analysis["runs"] if run["mode"] == "qualification"]
    if len(runs) != 1:
        raise ValueError("exactly one qualification run required")
    rows = runs[0]["rows"]
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.7), constrained_layout=True)
    colors = {"forward": "#bd642d", "reverse": "#186b68"}
    labels = {"forward": "Forward: five JVPs", "reverse": "Reverse: scalar VJP"}
    for mode_index, mode in enumerate(("forward", "reverse")):
        offset = (mode_index - .5) * .22
        for level, row in enumerate(rows):
            methods = [case["methods"][mode] for case in row["cases_detail"]]
            costs = [method["inclusive_seconds"] for method in methods]
            counts = [method.get("fit_counts", {}).get("gradient_evaluations", np.nan) for method in methods]
            positions = level + offset + np.linspace(-.025, .025, len(methods))
            for panel, values in enumerate((costs, counts)):
                for index, method in enumerate(methods):
                    axes[panel].scatter(positions[index], values[index], color=colors[mode], s=38,
                                        marker="o" if method["endpoint_pass"] else "x", alpha=.78,
                                        label=labels[mode] if level == 0 and index == 0 else None)
                if all(method["endpoint_pass"] for method in methods):
                    axes[panel].plot([level + offset - .065, level + offset + .065],
                                     [np.mean(values)] * 2, color=colors[mode], linewidth=2.4)
    for axis in axes:
        axis.set_xticks(range(len(rows)), ["0" if row["noise_std"] == 0 else f"{row['noise_std']:.0e}" for row in rows])
        axis.set_xlabel("Event observation noise standard deviation")
        axis.set_ylim(bottom=0)
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(axis="y", alpha=.2)
    axes[0].set_title("A  End-to-end recorded cost", loc="left", fontweight="bold")
    axes[0].set_ylabel("Inclusive seconds per seed")
    axes[1].set_title("B  Actual gradient evaluations", loc="left", fontweight="bold")
    axes[1].set_ylabel("Both starts plus per-arm gradient QA")
    axes[0].legend(frameon=False, loc="lower left", fontsize=9)
    figure.suptitle("HCSN: identical L-BFGS-B, starts, bounds and gradient QA", fontsize=13, fontweight="bold")
    figure.supxlabel("Three fixed seeds; dots = every workflow, bars = passing group means. "
                       "Cross = failed gate. Local CPU; not universal speed evidence.", fontsize=9)
    output.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".png", ".svg"):
        destination = output.with_suffix(suffix)
        if destination.exists():
            raise FileExistsError(destination)
        figure.savefig(destination, dpi=190, metadata={"Creator": "HCSN verified-record plotting"})
        if suffix == ".svg":
            destination.write_text("\n".join(line.rstrip() for line in destination.read_text().splitlines()) + "\n")
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    render(arguments.analysis, arguments.output)


if __name__ == "__main__":
    main()
