"""Plot the frozen fresh-cohort result without changing any fitted profile."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    if result["status"] != "CONFIRMED" or result["sampling_units"] != 8:
        raise ValueError("the complete frozen eight-seed confirmation is required")
    names = ["frozen", "independent8", "independent36", "coupled8", "replay_logistic"]
    labels = [
        "Frozen",
        "Independent8",
        "Independent36",
        "Coupled8",
        "Replay logistic *",
    ]
    blue, orange, grey = "#1778A8", "#B65325", "#8995A5"
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(13.6, 6.5), gridspec_kw={"width_ratios": [1.12, 1]}
    )
    fig.patch.set_facecolor("#FCFCFC")
    raw = [result["mean_scores"][name]["raw"]["nll"] for name in names]
    calibrated = [result["mean_scores"][name]["calibrated"]["nll"] for name in names]
    for y, (a, b) in enumerate(zip(raw, calibrated)):
        color = orange if names[y] == "replay_logistic" else blue
        left.plot([a, b], [y, y], color="#B9C2CC", linewidth=2, zorder=1)
        left.scatter(
            a, y, s=58, facecolor="white", edgecolor=grey, linewidth=1.8, zorder=3
        )
        left.scatter(b, y, s=66, color=color, zorder=3)
        left.annotate(
            f"{a:.3f}",
            (a, y),
            xytext=(4, 10),
            textcoords="offset points",
            color=grey,
            fontsize=10,
        )
        left.annotate(
            f"{b:.3f}",
            (b, y),
            xytext=(4, -17),
            textcoords="offset points",
            color=color,
            fontsize=10,
        )
    uniform = result["uniform"]["nll"]
    left.axvline(uniform, color="#374151", linestyle="--", linewidth=1.2)
    left.set_yticks(range(len(labels)), labels)
    left.set_ylim(4.65, -0.7)
    left.set_xlim(
        max(0, min(calibrated + raw + [uniform]) - 0.10),
        max(raw + calibrated + [uniform]) + 0.13,
    )
    left.xaxis.set_major_locator(MaxNLocator(6))
    left.set_xlabel("Mean confirmation NLL (lower is better)")
    left.set_title(
        "Raw and calibrated probabilities", loc="left", pad=20, fontweight="bold"
    )
    left.grid(axis="x", alpha=0.15)
    left.legend(
        handles=[
            Line2D(
                [],
                [],
                marker="o",
                color="none",
                markeredgecolor=grey,
                markerfacecolor="white",
                label="Raw",
            ),
            Line2D(
                [],
                [],
                marker="o",
                color="none",
                markerfacecolor=blue,
                markeredgecolor=blue,
                label="Calibrated",
            ),
            Line2D([], [], color="#374151", linestyle="--", label="Uniform: ln 2"),
        ],
        loc="lower right",
        frameon=False,
        fontsize=9,
    )
    rows = result["by_seed"]
    y = np.arange(len(rows))
    comparisons = [
        (
            "calibrated_coupled8_minus_uniform",
            -0.12,
            blue,
            "o",
            "Coupled8 minus uniform",
        ),
        (
            "calibrated_coupled8_minus_calibrated_replay_logistic",
            0.12,
            orange,
            "D",
            "Coupled8 minus replay logistic",
        ),
    ]
    for name, offset, color, marker, label in comparisons:
        values = [row["deltas"][name] for row in rows]
        right.scatter(
            values, y + offset, s=42, color=color, marker=marker, label=label, zorder=3
        )
    right.axvline(0, color="#374151", linestyle="--", linewidth=1.2)
    right.set_yticks(y, [str(row["seed"]) for row in rows])
    right.set_ylim(7.7, -0.8)
    right.xaxis.set_major_locator(MaxNLocator(5))
    right.set_xlabel("Paired NLL difference (negative favors Coupled8)")
    right.set_title("Every independent seed", loc="left", pad=20, fontweight="bold")
    right.grid(axis="x", alpha=0.15)
    right.legend(
        loc="lower left", bbox_to_anchor=(-0.02, -0.25), frameon=False, fontsize=9
    )
    fig.suptitle(
        "Fresh confirmation after independent calibration",
        x=0.04,
        y=0.97,
        ha="left",
        fontsize=19,
        fontweight="bold",
    )
    new_task_nll = float(
        np.mean(
            [
                panel["arms"]["coupled8"]["calibrated"]["nll"]
                for case in result["cases"]
                for panel in case["panels"]
                if panel["task"] == 1
            ]
        )
    )
    comparison = ">" if new_task_nll > uniform else "<="
    fig.text(
        0.04,
        0.91,
        f"24 cases retained  |  8 independent seeds  |  Coupled8 new-task NLL: {new_task_nll:.4f} {comparison} uniform {uniform:.4f}",
        color="#516071",
        fontsize=11,
    )
    fig.text(
        0.04,
        0.078,
        "Calibration: 128 Gaussian rows per case. Confirmation: 2 tasks x 2 input families x 64 rows per case.",
        fontsize=9,
        color="#516071",
    )
    fig.text(
        0.04,
        0.039,
        "* Replay logistic revisits 64 historical labels with a separate training budget. Parameters and total cost are not matched.",
        fontsize=9,
        color="#516071",
    )
    fig.subplots_adjust(left=0.15, right=0.97, bottom=0.24, top=0.80, wspace=0.43)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=190, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    main()
