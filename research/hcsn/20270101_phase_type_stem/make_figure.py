"""Plot saved measurements only; do not execute or select any model."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    root = Path(__file__).resolve().parent
    initial = json.loads((root / "evidence/hia_v1_results.json").read_text())
    fresh = json.loads((root / "evidence/confirmation_v2_results.json").read_text())
    groups = ["frequent", "irregular", "longer_horizon"]
    labels = ["Frequent", "Irregular", "Longer horizon"]
    palette = ["#145d73", "#bf5b37", "#676584", "#7e8d96"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.labelcolor": "#243544", "text.color": "#243544",
                         "axes.edgecolor": "#c3cbd0", "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5), gridspec_kw={"width_ratios": [1.1, 1]})
    fig.patch.set_facecolor("#fafaf7")
    for ax in axes:
        ax.set_facecolor("#fafaf7")
    methods = [("authored_phase_cell", "Authored phase cell = exact Bayes"),
               ("two_state_bayes_matched_mean_dwell", "Two-state Bayes, matched mean dwell"),
               ("latest_sensor_with_exact_time_prior", "Latest sensor + exact time prior"),
               ("seeded_half_rate_parent", "Deliberately half-rate parent")]
    for (key, label), color in zip(methods, palette):
        values = [fresh["groups"][g]["metrics"][key]["log_loss"] for g in groups]
        axes[0].plot(range(3), values, marker="o", linewidth=1.8, color=color, label=label)
    axes[0].set_xticks(range(3), labels)
    axes[0].set_ylabel("Mean natural-log loss (lower is better)")
    axes[0].set_ylim(.52, .72)
    axes[0].set_title("Fresh confirmation: 2,000 episodes per group", loc="left", pad=16)
    axes[0].grid(axis="y", alpha=.2)
    axes[0].legend(loc="upper left", fontsize=8, frameon=False)
    for run, offset, color, label in [(initial, -.11, "#9aabb5", "Initial panel"),
                                      (fresh, .11, palette[0], "Fresh confirmation")]:
        values, lows, highs = [], [], []
        for group in groups:
            p = run["groups"][group]["paired"]["two_state_bayes_matched_mean_dwell"]["log_loss"]
            value = p["baseline_minus_candidate"]
            low, high = p["approximate_normal_95pct_ci"]
            values.append(value); lows.append(value-low); highs.append(high-value)
        axes[1].errorbar(values, np.arange(3)+offset, xerr=[lows, highs], fmt="o",
                         capsize=4, markersize=6, color=color, label=label)
    axes[1].axvline(0, color="#929b9f", linewidth=1, linestyle="--")
    axes[1].set_yticks(range(3), labels)
    axes[1].set_ylim(2.9, -.4)
    axes[1].set_xlim(-.003, .027)
    axes[1].set_xlabel("Log-loss improvement over two-state Bayes")
    axes[1].set_title("Paired differences with descriptive 95% intervals", loc="left", pad=16)
    axes[1].legend(loc="lower right", fontsize=9, frameon=False)
    axes[1].grid(axis="x", alpha=.2)
    fig.suptitle("Directly authored HCSN phase belief", x=.06, ha="left", fontsize=19, weight="bold")
    fig.text(.06, .905, "Known synthetic generator • no gradients, fitting or GPU • exact four-state reference")
    fig.text(.06, .045, "12,000 distinct episodes across two panels. HIA replays are not extra samples.\n"
             "Intervals are paired normal approximations, without simultaneous multiple-comparison adjustment.",
             fontsize=9, color="#516471")
    fig.subplots_adjust(left=.07, right=.98, top=.82, bottom=.23, wspace=.36)
    fig.savefig(root / "phase_confirmation.png", dpi=180, facecolor=fig.get_facecolor())
    fig.savefig(root / "phase_confirmation.svg", facecolor=fig.get_facecolor(), metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
