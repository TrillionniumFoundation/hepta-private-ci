"""Plot the frozen development results; no model or scorer is executed."""

import argparse
import csv
from fractions import Fraction
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--scores", type=Path, default=base / "scores_20261219")
    parser.add_argument("--split", default="sealed_test")
    parser.add_argument("--contexts", type=int, default=32)
    parser.add_argument("--output-prefix", type=Path, default=base / "RESULTS_FIGURE")
    args = parser.parse_args()
    scores = args.scores
    with (scores / "ACTUAL_GROUP_SUMMARIES.csv").open(newline="") as f:
        actual = list(csv.DictReader(f))
    with (scores / "EXACT_CONDITIONAL_GROUPS.csv").open(newline="") as f:
        exact = list(csv.DictReader(f))
    arms = ["initial", "conditional_nll", "ndu"]
    labels = ["Count initialization", "Conditional NLL", "NDU"]
    colors = ["#66788A", "#2274A5", "#D57027"]
    aggregate = {
        r["arm"]: r for r in exact
        if r["split"] == args.split and r["participant_id"] == "all"
    }
    draws = {
        (r["arm"], r["mode"]): r for r in actual
        if r["split"] == args.split and r["participant_id"] == "all"
        and r["base_seed"] == "all_draws"
    }
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "svg.fonttype": "none", "pdf.fonttype": 42,
    })
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.2))
    x = np.arange(3)
    ax = axes[0, 0]
    for offset, mode, alpha in [(-0.18, "local", 0.4), (0.18, "bridge", 1.0)]:
        values = [100 * float(Fraction(draws[a, mode]["mean_missing_accuracy"])) for a in arms]
        bars = ax.bar(x + offset, values, 0.34, color=colors, alpha=alpha,
                      label="Local mask" if mode == "local" else "Full conditional bridge")
        ax.bar_label(bars, fmt="%.1f", padding=3, fontsize=9)
    ax.set(title="A  Actual generated missing-character accuracy", ylabel="Accuracy (%)",
           xticks=x, xticklabels=labels, ylim=(0, 70))
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    ax = axes[0, 1]
    values = [float(aggregate[a]["conditional_ce_rho_2"]) for a in arms]
    bars = ax.bar(x, values, color=colors, width=0.58)
    ax.bar_label(bars, fmt="%.4f", padding=4)
    ax.set(title="B  Complete conditional-law utility", ylabel="Entropic CE (rho = 2)",
           xticks=x, xticklabels=labels, ylim=(0, max(values) * 1.25))
    ax.text(0.03, 0.93, "Finite-state path integration; not 3-draw estimates",
            transform=ax.transAxes, fontsize=8.5)
    ax = axes[1, 0]
    values = [100 * float(aggregate[a]["mean_conditional_reference_probability"]) for a in arms]
    bars = ax.bar(x, values, color=colors, width=0.58)
    ax.bar_label(bars, fmt="%.2f", padding=4)
    ax.set(title="C  Whole-caption success probability", ylabel="Probability (%)",
           xticks=x, xticklabels=labels, ylim=(0, max(values) * 1.30))
    caption_winner = "Conditional NLL" if values[1] > values[2] else "NDU"
    ax.text(0.03, 0.93, caption_winner + " is higher on this separate metric",
            transform=ax.transAxes, fontsize=8.5)
    ax = axes[1, 1]
    participants = sorted({r["participant_id"] for r in exact
                           if r["split"] == args.split and r["participant_id"] != "all"})
    rows = {(r["participant_id"], r["arm"]): r for r in exact if r["split"] == args.split}
    diffs = [float(rows[p, "ndu"]["conditional_ce_rho_2"])
             - float(rows[p, "conditional_nll"]["conditional_ce_rho_2"]) for p in participants]
    ax.axvline(0, color="#777777", linewidth=1)
    for i, (p, d) in enumerate(zip(participants, diffs)):
        color = "#B54747" if d < 0 else colors[2]
        ax.plot([0, d], [i, i], color=color, linewidth=2)
        ax.scatter([d], [i], color=color, s=45, zorder=3)
        ax.annotate(f"{d:+.4f}", (d, i), xytext=(6 if d >= 0 else -6, 0),
                    textcoords="offset points", ha="left" if d >= 0 else "right", va="center")
    ax.set(title="D  Participant-level utility differences", xlabel="NDU minus conditional NLL",
           yticks=range(len(participants)), yticklabels=participants,
           xlim=(min(-0.006, min(diffs)) * 1.8, max(0.006, max(diffs)) * 1.5),
           ylim=(-0.7, len(participants) - 0.3))
    ax.invert_yaxis()
    for ax in axes.flat:
        ax.set_axisbelow(True)
        ax.grid(axis="y" if ax is not axes[1, 1] else "x", alpha=0.15)
    study = "prospective participant follow-up" if args.split == "prospective" else "frozen development study"
    fig.suptitle("Conditional generation and NDU: " + study,
                 fontsize=16, fontweight="bold", y=0.98)
    fig.text(0.5, 0.035,
             (f"{args.contexts} prospective contexts; frozen existing checkpoints; 3 draws per context in A.\n"
              if args.split == "prospective" else
              f"{args.contexts} reused development contexts; one initialization; 3 draws per context in A.\n") +
             "B-D integrate each complete finite conditional law. All outputs and checkpoints were frozen before scoring.\n"
             "Order-two ASCII model; no claim of multimodal foundation-model performance or population significance.",
             ha="center", va="bottom", fontsize=9, color="#444444")
    fig.tight_layout(rect=(0, 0.12, 1, 0.94), h_pad=2.5, w_pad=2.5)
    for ext in ["svg", "pdf", "png"]:
        fig.savefig(args.output_prefix.with_suffix("." + ext), dpi=180, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
