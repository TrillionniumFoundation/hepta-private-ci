"""Render the complete paired development comparison from retained CSV values."""
import csv
import hashlib
import json
from fractions import Fraction
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    root = Path(__file__).resolve().parent.parent
    scores = root / "semantic_scores/results"
    with (scores / "GROUP_METRICS.csv").open() as stream:
        groups = list(csv.DictReader(stream))
    with (scores / "PAIRED_GROUPS.csv").open() as stream:
        pairs = list(csv.DictReader(stream))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 3, figsize=(15, 5), gridspec_kw={"width_ratios": [1.25, 1, 1.1]})
    colors = {"v2_mask_only": "#9CA3AF", "initial": "#64748B",
              "conditional_nll": "#2563EB", "ndu": "#D97706"}
    names = {"v2_mask_only": "Mask only (v2)", "initial": "Initial guide",
             "conditional_nll": "NLL guide", "ndu": "NDU guide"}
    arms = ("v2_mask_only", "initial", "conditional_nll", "ndu")

    def group(arm, split):
        matches = [row for row in groups if row["arm"] == arm and row["split"] == split
                   and row["participant_id"] == "all"]
        if len(matches) != 1:
            raise ValueError((arm, split))
        return matches[0]

    splits = ("train", "calibration", "sealed_test")
    positions = np.arange(3)
    for index, arm in enumerate(arms):
        values = [100*float(Fraction(group(arm, split)["mean_missing_accuracy"])) for split in splits]
        axes[0].bar(positions+(index-1.5)*.18, values, width=.17,
                    color=colors[arm], label=names[arm],
                    hatch="//" if arm == "v2_mask_only" else None,
                    edgecolor="white", linewidth=.5)
    axes[0].set_xticks(positions, ["Train", "Calibration", "Development test"])
    axes[0].set_ylabel("Mean missing-character accuracy (%)")
    axes[0].set_ylim(0, 25)
    axes[0].set_title("A  Semantic recovery")
    axes[0].legend(frameon=False, ncols=2, fontsize=8, loc="upper left")
    axes[0].grid(axis="y", alpha=.18)
    axes[0].set_axisbelow(True)

    test_pairs = sorted([row for row in pairs if row["comparison_kind"] == "within_v3"
                         and row["first_arm"] == "ndu" and row["second_arm"] == "conditional_nll"
                         and row["split"] == "sealed_test" and row["participant_id"] != "all"],
                        key=lambda row: row["participant_id"])
    deltas = [100*float(Fraction(row["mean_missing_difference"])) for row in test_pairs]
    axes[1].bar([row["participant_id"] for row in test_pairs], deltas,
                color=["#D97706" if value > 0 else "#475569" for value in deltas])
    axes[1].axhline(0, color="#334155", linewidth=.8)
    for index, value in enumerate(deltas):
        axes[1].text(index, value+(.35 if value >= 0 else -.35), f"{value:+.2f}",
                     ha="center", va="bottom" if value >= 0 else "top", fontsize=9)
    axes[1].set_ylim(-5, 12)
    axes[1].set_ylabel("NDU minus NLL (percentage points)")
    axes[1].set_title("B  All four test participants")
    axes[1].text(.5, .94, "32 paired contexts: 2 wins / 29 ties / 1 loss",
                 transform=axes[1].transAxes, ha="center", fontsize=8)
    axes[1].grid(axis="y", alpha=.18)
    axes[1].set_axisbelow(True)

    active = arms[1:]
    prep = [float(group(arm, "all_records")["preparation_wall_seconds"]) for arm in active]
    generation = [float(group(arm, "all_records")["generation_wall_seconds"]) for arm in active]
    axes[2].bar(range(3), prep, color="#94A3B8", label="Preparation")
    axes[2].bar(range(3), generation, bottom=prep, color="#0F766E", label="Generation")
    axes[2].set_xticks(range(3), ["Initial", "NLL", "NDU"])
    axes[2].set_ylabel("Observed wall seconds per 96 outputs")
    axes[2].set_ylim(0, 125)
    axes[2].set_title("C  Recorded work by guide")
    axes[2].legend(frameon=False, ncols=2, fontsize=8, loc="upper right")
    for index, (first, second) in enumerate(zip(prep, generation)):
        axes[2].text(index, first+second+2, f"{first+second:.1f} s", ha="center", fontsize=9)
    axes[2].text(.5, .91, "Shared setup excluded; full actor = 497.97 s",
                 transform=axes[2].transAxes, ha="center", fontsize=8)
    axes[2].grid(axis="y", alpha=.18)
    axes[2].set_axisbelow(True)
    fig.suptitle("Frozen Qwen + finite lookahead: quality improves, exact recovery remains 0 / 288",
                 fontsize=15, fontweight="bold", y=.99)
    fig.text(.5, .01,
             "Reused development cohort, one sample per arm/context. v2 is a separate-run reference. "
             "Fixed arm order; wall differences are descriptive. No Qwen weight updates.",
             ha="center", fontsize=9, color="#475569")
    fig.tight_layout(rect=(0, .065, 1, .93), w_pad=2.5)
    destination = root / "plots"
    for suffix in ("png", "pdf", "svg"):
        fig.savefig(destination / ("Guided_Qwen_Results_20261219."+suffix), dpi=220,
                    bbox_inches="tight", facecolor="white")
    sources = [scores/"GROUP_METRICS.csv", scores/"PAIRED_GROUPS.csv", Path(__file__)]
    (destination / "FIGURE_SOURCES.json").write_text(json.dumps({
        "scope": "Descriptive visualization of retained scores; no new metrics or experiments",
        "sources": [{"path": str(p.relative_to(root)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                    for p in sources],
    }, indent=2)+"\n")


if __name__ == "__main__":
    main()
