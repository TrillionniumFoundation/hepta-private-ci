"""Plot frozen evaluation scores without fitting or changing candidates."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("--evaluation", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
records = json.loads(args.evaluation.read_text())["records"]
names = [
    "no_cross",
    "dense",
    "ring16",
    "two_direct2",
    "collector16",
    "random16",
    "random_search16",
    "adaptive_swap16",
]
seeds = [65201, 65203, 65209]
table = []
fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.8), sharey=True, layout="constrained")
for axis, split in zip(axes, ("id", "ood"), strict=True):
    for row, name in enumerate(names):
        values = [
            next(
                r["mse"]
                for r in records
                if r["graph"] == name
                and r["distribution"] == split
                and r["seed"] == seed
            )
            for seed in seeds
        ]
        mean = float(np.mean(values))
        color = (
            "#118577"
            if name == "two_direct2"
            else "#cc862d"
            if name == "adaptive_swap16"
            else "#c5cdd3"
        )
        axis.barh(row, mean, height=0.66, color=color, zorder=2)
        for value, shift, marker, seed in zip(
            values, (-0.14, 0, 0.14), ("o", "s", "^"), seeds, strict=True
        ):
            axis.scatter(
                value,
                row + shift,
                marker=marker,
                s=24,
                facecolor="white",
                edgecolor="#263a4b",
                linewidth=0.8,
                zorder=3,
                label=str(seed) if row == 0 else None,
            )
        axis.text(
            0.985,
            row,
            f"{mean:.4f}",
            va="center",
            ha="right",
            transform=axis.get_yaxis_transform(),
            fontsize=8.5,
            color="#25323b",
        )
        table.append(
            {
                "graph": name,
                "distribution": split,
                "mean_mse": mean,
                **{
                    f"seed_{seed}": value
                    for seed, value in zip(seeds, values, strict=True)
                },
            }
        )
    axis.set_title(
        "Fresh ID" if split == "id" else "Fresh OOD: amplitude x1.5", fontsize=12
    )
    axis.set_xlabel("Mean squared error (lower is better)")
    axis.set_xlim(0, 0.39 if split == "id" else 0.90)
    axis.grid(axis="x", color="#e7ecef", zorder=0)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.tick_params(axis="y", length=0)
axes[0].set_yticks(range(len(names)), names)
axes[0].invert_yaxis()
fig.legend(
    *axes[1].get_legend_handles_labels(),
    title="Fixed template",
    loc="lower center",
    bbox_to_anchor=(0.5, -0.085),
    ncol=3,
    frameon=False,
    fontsize=8,
    title_fontsize=8,
)
fig.suptitle("Cell circuits: adaptive rewiring and simple routes", fontsize=15)
fig.supxlabel(
    "Bars: means across three fixed templates. Points: individual templates.\n1024 fresh episodes per template and split; all readouts refitted under the same protocol.",
    fontsize=9,
)
for extension in ("png", "svg"):
    fig.savefig(
        args.output / ("circuit_results." + extension), dpi=170, bbox_inches="tight"
    )
with (args.output / "CIRCUIT_RESULTS.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(table[0]))
    writer.writeheader()
    writer.writerows(table)
print(
    json.dumps(
        {"output_rows": len(table), "task_fits": 0, "plot_source": str(args.evaluation)}
    )
)
