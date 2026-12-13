"""Reproduce descriptive figures from the complete sealed context evaluation."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent


def main():
    analysis = json.loads((HERE / "CONTEXT_ANALYSIS.json").read_text())
    evaluation = json.loads((HERE / "context_evaluation/EVALUATION.json").read_text())
    conditions = ["id", "amplitude", "timing", "distractor", "half_step", "quarter_step", "eighth_step"]
    labels = ["ID", "Amplitude", "Timing", "Noise", "dt / 2", "dt / 4", "dt / 8"]
    arms = ["hcsn", "financial_polynomial", "quadratic_polynomial", "tanh"]
    names = ["HCSN", "Financial force + polynomial readout", "Quadratic force + polynomial readout", "tanh (base-step state count matched)"]
    colors = ["#155B83", "#CE7D27", "#798576", "#AD4159"]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "savefig.facecolor": "white"})
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.4), gridspec_kw={"width_ratios": [2, 1]})
    ax = axes[0]
    for arm, name, color in zip(arms, names, colors):
        values = [analysis["mse_context_gate"][arm][c] for c in conditions]
        ax.plot(range(7), values, marker="o", linewidth=1.8, label=name, color=color)
    ax.set(yscale="log", xticks=range(7), xticklabels=labels, ylabel="Mean squared error (lower is better)",
           title="Frozen encoder + observable-query interaction")
    ax.grid(axis="y", alpha=.2, which="both")
    ax.legend(fontsize=8.5, loc="upper left")
    ax = axes[1]
    for arm, name, color in zip(arms, names, colors):
        x = analysis["median_encoder_seconds_per_512_episodes"][arm]["id"]
        y = analysis["mse_context_gate"][arm]["id"]
        ax.scatter(x, y, s=65, color=color)
        label = {"hcsn": "HCSN", "financial_polynomial": "Financial / polynomial",
                 "quadratic_polynomial": "Quadratic / polynomial", "tanh": "tanh"}[arm]
        ax.annotate(label, (x, y), xytext=(5, 7), textcoords="offset points", fontsize=8)
    ax.set(xlim=(0, .23), ylim=(7e-6, 1.1e-4), yscale="log", ylabel="ID MSE",
           xlabel="Recorded encoder seconds / 512 episodes", title="Observed CPU cost and ID error")
    ax.grid(alpha=.2)
    fig.suptitle("HCSN context-gate diagnostic: all weights sealed before fresh evaluation", fontsize=13, y=1.01)
    fig.text(.01, -.045, "Six paired initialization seeds; two shared holdout populations. Lines show means, not confidence intervals.\n"
             "50 readout coefficients for every gated arm; 24 frozen features. NumPy CPU timings are observational, not GPU or training-speed claims.", fontsize=9)
    fig.tight_layout()
    for suffix in ("png", "svg"):
        fig.savefig(HERE / f"context_comparison.{suffix}", dpi=180, bbox_inches="tight")
    svg = HERE / "context_comparison.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)
    print(json.dumps({"plotted_evaluation_rows": len(evaluation["rows"]), "output": "context_comparison.png"}))


if __name__ == "__main__":
    main()
