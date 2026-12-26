"""Plot every saved qualification observation without replacing rejections by zero."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


LABELS = {"prefix": "Closed-form prefix", "pair_gls": "Disjoint-pair GLS",
          "prefix_forward": "Prefix + forward fit", "fixed_forward": "Fixed-start forward fit",
          "bp": "Reverse BP baseline"}
COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#555555"]


def render(analysis_path, destination):
    analysis = json.loads(analysis_path.read_text())
    runs = [run for run in analysis["runs"] if run["mode"] == "qualification"]
    if len(runs) != 1:
        raise ValueError("Exactly one qualification run is required")
    rows = runs[0]["rows"]
    methods = list(dict.fromkeys(row["method"] for row in rows))
    levels = sorted({row["noise_std"] for row in rows})
    if (methods != list(LABELS) or levels != [0., 1e-7, 1e-5, 1e-4]
            or runs[0]["protocol_schema"] != "hcsn.event-noise.stress-protocol.v2"
            or any(row["cases"] != 3 for row in rows)):
        raise ValueError("This figure targets the frozen five-arm four-level protocol")
    lookup = {(row["noise_std"], row["method"]): row for row in rows}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "svg.hashsalt": "hcsn-noise-qualification-20261221"})
    figure, axes = plt.subplots(2, 2, figsize=(12.2, 8.5))
    specs = [(axes[0, 0], "rmse", "A  Clean heldout error", "Event-mass RMSE"),
             (axes[0, 1], "inclusive_seconds", "B  Recorded workflow cost", "Seconds / seed"),
             (axes[1, 0], "parameter_max_error", "C  Parameter recovery", "Maximum absolute error")]
    for axis, field, title, ylabel in specs:
        contains_zero = False
        for method_index, method in enumerate(methods):
            medians = []
            for position, noise_std in enumerate(levels):
                row = lookup[(noise_std, method)]
                values = [value for value in row[field] if value is not None]
                if not all(np.isfinite(value) and value >= 0 for value in values):
                    raise ValueError("Invalid plotted value")
                contains_zero = contains_zero or any(value == 0 for value in values)
                complete = field != "inclusive_seconds" or row["rejections"] == 0
                medians.append(float(np.median(values)) if values and complete else np.nan)
                jitter = np.linspace(-.035, .035, len(values))
                for index, value in enumerate(values):
                    rejected = field == "inclusive_seconds" and row["rmse"][index] is None
                    if rejected:
                        axis.scatter(position + jitter[index], value, color=COLORS[method_index],
                                     s=35, marker="x", linewidths=1.3, zorder=4)
                    else:
                        axis.scatter(position + jitter[index], value, color=COLORS[method_index], s=22, alpha=.7,
                                     marker="o", linewidths=.6, edgecolors="white", zorder=3)
            axis.plot(range(len(levels)), medians, color=COLORS[method_index], linewidth=1.5,
                      label=LABELS[method], alpha=.85)
        if contains_zero:
            axis.set_yscale("symlog", linthresh=1e-16)
        else:
            axis.set_yscale("log")
        axis.set_xticks(range(len(levels)), ["0", "$10^{-7}$", "$10^{-5}$", "$10^{-4}$"])
        axis.set_xlabel("Training observation noise standard deviation")
        axis.set_ylabel(ylabel)
        axis.set_title(title, loc="left", weight="bold", pad=10)
        axis.grid(axis="y", alpha=.18)
    axes[0, 0].plot(range(4), [1e-8, 2e-7, 2e-5, 2e-4], color="#222222", linestyle="--", alpha=.6,
                    linewidth=1.1, label="Frozen RMSE gate")
    gate_axis = axes[1, 1]
    counts = np.asarray([[lookup[(noise_std, method)]["endpoint_passes"] for noise_std in levels] for method in methods])
    total = lookup[(levels[0], methods[0])]["cases"]
    gate_axis.imshow(counts, cmap="Blues", vmin=0, vmax=total, aspect="auto")
    for method_index, method in enumerate(methods):
        for level_index, noise_std in enumerate(levels):
            row = lookup[(noise_std, method)]
            label = f"{row['endpoint_passes']}/{row['cases']}"
            if row["rejections"]:
                label += f"\n{row['rejections']} rejected"
            gate_axis.text(level_index, method_index, label, ha="center", va="center",
                           color="white" if row["endpoint_passes"] > total / 2 else "#222222", fontsize=10)
    gate_axis.set_xticks(range(4), ["0", "$10^{-7}$", "$10^{-5}$", "$10^{-4}$"])
    gate_axis.set_yticks(range(len(methods)), [LABELS[method] for method in methods], fontsize=9)
    gate_axis.set_title("D  Heldout error + mass gates", loc="left", weight="bold", pad=10)
    gate_axis.set_xlabel("Training observation noise standard deviation")
    figure.suptitle("HCSN: continuous population-flow inverse learning", fontsize=17, weight="bold", y=.99)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, .034), ncol=3, frameon=False, fontsize=9)
    figure.text(.5, .008, "Three unseen seeds. A/C: returned candidates; B: every attempt, x = rejection (no cost median). Lines = medians.\n"
                "Three cells / five unknowns / known initial state. Local CPU timings include BP gradient QA; not lifecycle cost. D retains all failures.",
                ha="center", fontsize=8, color="#555555")
    figure.tight_layout(rect=(0, .10, 1, .96), h_pad=2., w_pad=2.)
    for suffix in (".png", ".svg"):
        path = destination.with_suffix(suffix)
        if path.exists():
            raise FileExistsError(path)
        metadata = {"Date": None} if suffix == ".svg" else {"Software": "Hepta HCSN qualification audit"}
        figure.savefig(path, dpi=180, bbox_inches="tight", metadata=metadata)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    arguments = parser.parse_args()
    render(arguments.analysis, arguments.destination)


if __name__ == "__main__":
    main()
