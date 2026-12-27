"""Render retained independent-law comparisons; no model or sampling calls."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("eight_summary", type=Path)
    parser.add_argument("extension_results", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    eight = json.loads(args.eight_summary.read_text())
    extension = json.loads(args.extension_results.read_text())
    # Public scalar summaries suffice; no private states or weights are loaded.
    extension_cell = extension["aggregate"]["mixed"]["independent"]["frozen_value_safe_compensation"]
    extension_bad = extension_cell["all_state_negative_count"]
    extension_states = extension["complete_states"]
    arms = [
        ("exact_raw", "Exact quadratic solve"),
        ("projected_gradient", "Projected gradient (2,048 steps)"),
        ("upstream_nullspace", "Upstream nullspace edit"),
        ("random_matched", "Norm-matched random edit"),
        ("exact_q_only", "Exact: Q only"),
        ("exact_belief_only", "Exact: Belief only"),
    ]
    plt.rcParams.update({"font.size": 10.5, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 6.0), sharey=True)
    fig.subplots_adjust(left=.255, right=.97, bottom=.25, top=.77, wspace=.18)
    fig.suptitle("Fresh worlds: exact editing matches gradient optimization",
                 x=.04, y=.96, ha="left", fontsize=18, weight="bold")
    fig.text(.04, .90, "Complete fit53 Actor and state DAG | independent law | fixed global weights per method",
             fontsize=11, color="#55616B")
    colors = ["#176B98", "#176B98", "#647B89", "#89959E", "#A65D28", "#75459A"]
    y = np.arange(len(arms))
    for axis, split, title in zip(axes, ["iid", "ood"], ["IID-labelled domain", "OOD-labelled domain"]):
        for i, ((name, label), color) in enumerate(zip(arms, colors)):
            cell = eight["aggregate"][split]["independent"][name]
            axis.errorbar(cell["mean_delta"], i, xerr=cell["paired_se"], fmt="o",
                          ms=6.5, color=color, ecolor=color, capsize=4, elinewidth=1.6)
        axis.axvline(0, color="#535E68", lw=1, ls="--")
        axis.grid(axis="x", color="#E1E6EA", lw=.6)
        axis.set_title(title+"\n16 new physical worlds", fontsize=12)
        axis.set_xlabel("Mean root utility change vs parent")
        axis.set_xlim(-.075, .1)
        axis.set_xticks([-.05, 0, .05, .1])
    axes[0].set_yticks(y, [label for _, label in arms])
    axes[0].invert_yaxis()
    fig.text(.04, .16, "Bars show ±1 paired SE, not confidence intervals. The validation-gated arm equals the exact arm in this run.",
             fontsize=10.2, color="#55616B")
    fig.text(.04, .105, "Both domain configurations were used in editor training and validation; these are new-world tests, not an unseen editor domain.",
             fontsize=9.6, color="#55616B")
    fig.text(.04, .055, f"The separately frozen invariance-repair candidate regressed at {extension_bad:,} / {extension_states:,} states under this law; no quality or NDU acceptance.",
             fontsize=9.6, color="#55616B")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output.with_suffix(".png"), dpi=180, facecolor="white")
    fig.savefig(args.output.with_suffix(".pdf"), facecolor="white")
    plt.close(fig)
    print(json.dumps({"new_model_runs": 0, "png": str(args.output.with_suffix('.png'))}))


if __name__ == "__main__":
    main()
