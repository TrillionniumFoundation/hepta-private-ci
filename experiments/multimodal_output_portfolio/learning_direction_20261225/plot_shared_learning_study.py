"""Plot all fixed study comparisons; work units are abstract, outputs synthetic."""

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
    protocol = data["freeze"]["protocol"]
    lookup = {(r["objective"], r["seed"]): r for r in data["runs"]}
    rows = [lookup[(o, s)] for o in protocol["objectives"] for s in protocol["initial_seeds"]]
    assert len(rows) == 6 and len(lookup) == 6
    names = {"root_ce": "Root CE", "mean_conditional_ce": "Mean conditional CE", "risk_neutral": "Risk neutral"}
    palette = {"root_ce": "#176B87", "mean_conditional_ce": "#A75B22", "risk_neutral": "#7758A5"}
    colors = [palette[r["objective"]] for r in rows]
    labels = [f"{names[r['objective']]}\nseed {r['seed']}" for r in rows]
    x = np.arange(len(rows))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.8))
    gains = [r["dynamic_minus_selected_static_root_ce"] for r in rows]
    axes[0].bar(x, gains, color=colors, width=.64)
    axes[0].axhline(0, color="#39424E", linewidth=1)
    axes[0].set_title("Dynamic minus selected static\nRoot utility at risk parameter 4", loc="left")
    axes[0].set_ylabel("Difference in held-out utility")
    axes[0].margins(y=.22)
    for i, gain in enumerate(gains):
        axes[0].annotate(f"{gain:+.4f}", (i, gain), xytext=(0, 5 if gain >= 0 else -12), textcoords="offset points", ha="center", fontsize=8)
    for axis, metric, title, ylabel in [(axes[1], "joint_score", "Joint output quality", "Expected joint score"), (axes[2], "expected_units", "Work units consumed", "Expected work units")]:
        dynamic = [r["dynamic"]["heldout"][metric] for r in rows]
        static = [r["selected_static_heldout"][metric] for r in rows]
        for i, left, right, color in zip(x, dynamic, static, colors):
            axis.plot([i-.12, i+.12], [left, right], color=color, alpha=.5)
        axis.scatter(x-.12, dynamic, c=colors, s=47, marker="o", label="Dynamic")
        axis.scatter(x+.12, static, c=colors, s=60, marker="x", label="Selected static")
        axis.set_title(title, loc="left")
        axis.set_ylabel(ylabel)
    axes[1].set_ylim(0, 1.02)
    axes[2].set_ylim(0, protocol["hard_budget_units"]+.8)
    axes[2].axhline(protocol["hard_budget_units"], color="#888888", linewidth=1, linestyle="--")
    axes[2].text(.98, .91, "Hard cap: 15", transform=axes[2].transAxes, ha="right", color="#666666")
    axes[2].legend(frameon=False, loc="upper left", bbox_to_anchor=(0, .89))
    for axis in axes:
        axis.set_xticks(x, labels, rotation=50, ha="right", fontsize=8)
        axis.grid(axis="y", alpha=.15)
        axis.set_axisbelow(True)
    fig.suptitle("Finite two-output learning: all six frozen comparisons", x=.05, ha="left", fontsize=18, fontweight="bold")
    fig.text(.05, .89, f"{protocol['heldout']} held-out contexts | 2 seeds per objective | {data['freeze']['parameter_count']} shared parameters | {protocol['steps']} Adam steps", fontsize=11)
    fig.text(.05, .025, "Controller calls are charged. Static schedules are selected on validation data. Work units are abstract; outputs are synthetic binary symbols.", fontsize=10)
    fig.subplots_adjust(left=.055, right=.985, bottom=.30, top=.79, wspace=.31)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
