#!/usr/bin/env python3
"""Plot recorded growth and old-task loss; no model fitting or selection."""
import argparse
import csv
import gzip
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import t


def summary(values):
    values = np.asarray(values, dtype=float)
    radius = t.ppf(.975, len(values)-1) * np.std(values, ddof=1) / np.sqrt(len(values))
    return np.mean(values), radius


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    with gzip.open(args.evidence / "round_states.csv.gz", "rt") as handle:
        states = list(csv.DictReader(handle))
    with (args.evidence / "metrics_seed.csv").open() as handle:
        metrics = list(csv.DictReader(handle))
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 4.8), gridspec_kw={"width_ratios": [1, 1.25]})
    scenarios = [("piecewise_stationary", "Stationary piecewise", "#2457a7"),
                 ("piecewise_to_linear", "Piecewise to linear", "#008575"),
                 ("linear_noise_control", "Linear + noise control", "#666666")]
    rounds = np.arange(1, 9)
    for scenario, label, color in scenarios:
        means, intervals = [], []
        for round_index in rounds:
            values = [float(r["leaves"]) for r in states if r["scenario"] == scenario
                      and r["policy"] == "adaptive_split_prune" and int(r["round"]) == round_index]
            mean, radius = summary(values); means.append(mean); intervals.append(radius)
        means, intervals = np.asarray(means), np.asarray(intervals)
        axes[0].plot(rounds, means, marker="o", lw=2, color=color, label=label)
        axes[0].fill_between(rounds, means-intervals, means+intervals, color=color, alpha=.13)
    axes[0].axvline(4.5, color="#888888", ls="--", lw=1)
    axes[0].set(xlabel="Training round", ylabel="Adaptive leaf count", xticks=rounds,
                yticks=[1, 2, 3, 4], ylim=(.8, 4.2), title="Bounded structure changes")
    axes[0].legend(loc="center right", fontsize=8)
    policies = [("pooled_affine", "Pooled affine"), ("static_quadrants", "Static partition prior"),
                ("oracle_phase_schedule", "Phase-aware oracle"), ("adaptive_split_prune", "Adaptive split/prune"),
                ("random_split", "Random split"), ("residual_split_no_prune", "Residual split, no prune")]
    for index, (policy, label) in enumerate(policies):
        selected = [r for r in metrics if r["scenario"] == "piecewise_to_linear"
                    and r["policy"] == policy and r["panel"] == "old_piecewise_task"]
        before = summary([float(r["clipped_risk"]) for r in selected if r["version"] == "round4_checkpoint"])
        after = summary([float(r["clipped_risk"]) for r in selected if r["version"] == "final"])
        axes[1].plot([before[0], after[0]], [index, index], color="#c3c8ce", lw=2)
        axes[1].errorbar(before[0], index, xerr=before[1], fmt="o", color="#d8870d", capsize=3,
                         label="Round-4 model" if index == 0 else None)
        axes[1].errorbar(after[0], index, xerr=after[1], fmt="s", color="#b13a42", capsize=3,
                         label="Final model" if index == 0 else None)
    axes[1].set(yticks=np.arange(len(policies)), yticklabels=[p[1] for p in policies],
                xlim=(-.04, 1.04), xlabel="Old-task clipped loss (lower is better)", title="Drift reclaims nodes but forgets")
    axes[1].invert_yaxis()
    axes[1].legend(loc="upper center", bbox_to_anchor=(.5, -.18), fontsize=8, ncol=2)
    for ax in axes:
        ax.grid(alpha=.18); ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Controlled synthetic tree growth — independent seeds, no native or WAN claim", fontsize=12)
    fig.text(.5, .01, "Means and descriptive 95% intervals across seeds. Old-task labels are used only after training; refit and pruning effects are combined.",
             ha="center", fontsize=8)
    fig.tight_layout(rect=(0, .065, 1, .94))
    fig.savefig(args.evidence / "growth_and_retention.svg")
    fig.savefig(args.evidence / "growth_and_retention.png", dpi=160)


if __name__ == "__main__":
    main()
