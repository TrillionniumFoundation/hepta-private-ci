"""Plot the retained 65-point causal edit experiment without new model runs."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = args.results.read_bytes()
    expected = "66ad65ffd1797183c23674e033d9ffdc0436e94fa3b8047e9d643c8001401993"
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Result identity mismatch")
    data = json.loads(raw)
    rows = data["all_rows"]
    alpha = np.asarray([row["alpha"] for row in rows])
    blue, orange, purple, grey = "#176B98", "#CE5D21", "#75459A", "#606872"
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelcolor": "#26323D"})
    figure, axes = plt.subplots(3, 1, figsize=(10.5, 10.0), sharex=True)
    figure.subplots_adjust(top=.88, bottom=.14, left=.13, right=.97, hspace=.27)
    figure.suptitle("A structural repair can break a valuable action", x=.13,
                   y=.97, ha="left", fontsize=19, weight="bold")
    figure.text(.13, .92, "fit53 actual checkpoint | 65 fixed edit strengths | one previously exposed 368-state world",
                fontsize=10.4, color=grey)
    gap = np.asarray([row["action_gap_class_max_span"] for row in rows])
    belief = np.asarray([row["belief_class_max_span"] for row in rows])
    axes[0].plot(alpha, gap/gap[0], color=blue, lw=2.5, label="Q action-gap variation")
    axes[0].plot(alpha, belief/belief[0], color=purple, ls="--", lw=2, label="Belief variation")
    axes[0].set_ylabel("Cost dependence\n(relative to parent)")
    axes[0].legend(loc="upper right", frameon=False, fontsize=10)
    axes[0].text(.98, .45, "Complete removal at 1.0", transform=axes[0].transAxes,
                 ha="right", color=grey, fontsize=10)
    trace = data["critical_state"]["predicted_margin_trace"]
    margins = [row["predicted_read_minus_wait"] for row in trace]
    axes[1].plot(alpha, margins, color=orange, lw=2.5)
    axes[1].axhline(0, color=grey, lw=.9)
    axes[1].set_ylabel("Predicted READ − WAIT\n(state 68)")
    axes[1].text(.99, .82, "Parent predicted advantage: 0.000725\nActual continuation advantage: about 0.346",
                 transform=axes[1].transAxes, ha="right", va="top", fontsize=10, color=grey)
    for law, label, color, style in [("learned", "Worst state: stored law", orange, "-"),
                                     ("independent", "Worst state: independent law", purple, "--")]:
        axes[2].plot(alpha, [r["laws"][law]["all_state_min_delta"] for r in rows],
                     color=color, ls=style, lw=2, label=label)
    axes[2].plot(alpha, [r["laws"]["learned"]["root_delta"] for r in rows],
                 color=blue, lw=2.3, label="Root value change (both laws)")
    axes[2].set_ylabel("Policy value change\nversus parent")
    axes[2].set_xlabel("Charge-column reduction  α   (0 = parent; 1 = all 48 connections removed)")
    axes[2].legend(loc="lower right", frameon=False, fontsize=9.5)
    for ax in axes:
        ax.axvspan(0, 5/64, color="#5B9B74", alpha=.12)
        ax.axvline(6/64, color=grey, ls=":", lw=1)
        ax.grid(axis="y", color="#E4E8EC", lw=.6)
        ax.set_xlim(0, 1)
    figure.text(.13, .073, "Shaded: all tested states retain value through α = 5/64. First failed grid point: 6/64.",
                fontsize=10, color=grey)
    figure.text(.13, .045, "Root value alone misses the regression. This is an exposed-world mechanism result, not new-data or trading performance.",
                fontsize=9.3, color=grey)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.output.with_suffix(".png"), dpi=180, facecolor="white")
    figure.savefig(args.output.with_suffix(".pdf"), facecolor="white")
    plt.close(figure)
    print(json.dumps({"source_sha256": expected, "png": str(args.output.with_suffix('.png')),
                      "pdf": str(args.output.with_suffix('.pdf')), "new_model_runs": 0}))


if __name__ == "__main__":
    main()
