"""Plot all frozen HAR arms from the independently checked saved results."""
import csv
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent
ORDER = ["hcsn_full", "gru", "transformer", "lif", "hcsn_ridge",
         "hcsn_frozen_head", "raw_ridge"]
LABELS = ["HCSN · full BP", "GRU", "Transformer", "LIF · surrogate BP",
          "HCSN · fixed body + ridge", "HCSN · fixed body + AdamW head",
          "Input statistics + ridge"]


def main():
    report = json.loads((ROOT / "har/HAR_SAVED_REVIEW.json").read_text())
    if not report["passed"]:
        raise ValueError("saved-data qualification must pass")
    summaries = {x["arm"]: x for x in report["summary"]}
    rows = []
    for arm in ORDER:
        group = [x for x in report["rows"] if x["arm"] == arm]
        s = summaries[arm]
        rows.append(dict(arm=arm, parameters=group[0]["parameters"]["total"],
                         trainable_parameters=group[0]["parameters"]["trainable"],
                         accuracy_percent=100*s["accuracy_mean"],
                         accuracy_seed_sd_pp=100*s["accuracy_seed_sd"],
                         median_complete_fit_seconds=s["median_fit_seconds"],
                         mean_raw_cross_entropy=statistics.mean(x["test"]["cross_entropy"] for x in group),
                         mean_calibrated_cross_entropy=statistics.mean(x["calibrated_ce"] for x in group),
                         fitted_feature_realizations=s["fitted_feature_realizations"],
                         optimizer_seed_runs=s["optimizer_seed_runs"],
                         cost_repetitions=s["cost_repetitions"]))
    with (ROOT / "har/HAR_SUMMARY.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.left": False, "svg.hashsalt": "hcsn-har-20261228"})
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 6.4), sharey=True,
                             gridspec_kw={"width_ratios": [1.35, 1]})
    fig.subplots_adjust(left=.285, right=.98, bottom=.22, top=.83, wspace=.17)
    colors = ["#126b74", "#7b8794", "#7b8794", "#7b8794",
              "#c37526", "#c37526", "#a5adb5"]
    for i, (arm, color) in enumerate(zip(ORDER, colors)):
        s = summaries[arm]
        axes[0].barh(i, 100*s["accuracy_mean"], height=.58, color=color, alpha=.88)
        jitter = np.linspace(-.12, .12, len(s["accuracies"]))
        axes[0].scatter(100*np.array(s["accuracies"]), i+jitter, s=20,
                        color="#17222d", edgecolor="white", linewidth=.5, zorder=3)
        axes[0].text(100*max(s["accuracies"])+1.15, i,
                     f"{100*s['accuracy_mean']:.2f}%", va="center", fontsize=10)
        axes[1].barh(i, s["median_fit_seconds"], height=.58, color=color, alpha=.88)
        axes[1].scatter(s["all_fit_seconds"], i+jitter, s=20,
                        color="#17222d", edgecolor="white", linewidth=.5, zorder=3)
        axes[1].text(max(s["all_fit_seconds"])*1.11, i,
                     f"{s['median_fit_seconds']:.2f} s", va="center", fontsize=10)
    axes[0].set_yticks(range(len(ORDER)), LABELS)
    axes[0].invert_yaxis()
    axes[0].set_xlim(0, 100)
    axes[0].set_xlabel("Test accuracy (%) · mean across three runs")
    axes[1].set_xscale("log")
    axes[1].set_xlim(.6, 250)
    axes[1].set_xlabel("Complete fit subprocess time (s)\nMedian · logarithmic scale")
    for ax in axes:
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="x", alpha=.16)
        ax.set_axisbelow(True)
    fig.text(.035, .94, "HCSN: useful learned features, no measured training-time lead",
             fontsize=17, fontweight="bold", color="#17222d")
    fig.text(.035, .885, "UCI HAR · 7 prespecified arms · 21 completed fits · AMD Radeon 890M",
             fontsize=12, color="#465462")
    fig.text(.035, .12, "Dots show all runs; they are not confidence intervals. Ridge repeats use one deterministic feature representation.",
             fontsize=10, color="#465462")
    fig.text(.035, .077, "Fit time includes startup, learning/solves, validation and checkpoint I/O; final test is separate. Different objectives and attained quality.",
             fontsize=9.5, color="#465462")
    fig.text(.035, .035, "Frozen protocol and saved outputs; 458 independent consistency checks passed. No new training or model forward calls in this review.",
             fontsize=9.5, color="#465462")
    for extension in ("png", "svg"):
        fig.savefig(ROOT / f"har/HAR_ACCURACY_COST.{extension}", dpi=180,
                    facecolor="white", metadata={"Creator": "HCSN saved-result review"})
    plt.close(fig)
    print(json.dumps({"rows": len(rows), "plots": ["HAR_ACCURACY_COST.png", "HAR_ACCURACY_COST.svg"]}))


if __name__ == "__main__":
    main()
