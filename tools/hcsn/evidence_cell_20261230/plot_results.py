"""Render published first-run counts; never run or fit a model."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent / "results" / "QUALIFICATION.json"
    data = json.loads(source.read_text())
    methods = [("hcsn_fast", "HCSN fast"), ("hcsn_slow", "HCSN slow"),
               ("known_family_router", "Known-family router"), ("ewma_fast", "EWMA fast"),
               ("ewma_slow", "EWMA slow"), ("known_process_bayes", "Known-process Bayes"),
               ("last", "Last observation"), ("majority", "Majority"),
               ("erased_fast", "State erased: fast"), ("erased_slow", "State erased: slow")]
    families = ["static", "markov", "forced_switch", "all"]
    accuracy = np.array([[data["counts"][f][m]["accuracy"] * 100 for f in families]
                         for m, _ in methods])
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(12, 7.5), facecolor="white")
    grid = fig.add_gridspec(1, 2, width_ratios=[1.65, 1], wspace=.58,
                           left=.2, right=.96, bottom=.19, top=.83)
    ax = fig.add_subplot(grid[0, 0])
    ax.imshow(accuracy, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    ax.set_yticks(range(len(methods)), [name for _, name in methods])
    ax.set_xticks(range(4), ["Static", "Markov", "Forced switch", "Overall"])
    ax.tick_params(axis="both", length=0, pad=8)
    for y, (method, _) in enumerate(methods):
        for x, family in enumerate(families):
            counts = data["counts"][family][method]
            label = f'{accuracy[y, x]:.1f}%\n{counts["correct"]}/{counts["episodes"]}'
            ax.text(x, y, label, ha="center", va="center", fontsize=8.2,
                    color="white" if accuracy[y, x] > 66 else "#142d43")
    ax.set_title("Accuracy on the frozen first run", loc="left", fontsize=12,
                 fontweight="bold", pad=14)
    other = fig.add_subplot(grid[0, 1])
    fixes = [data["fast_to_slow"][f]["repair"] for f in families[:3]]
    losses = [data["fast_to_slow"][f]["loss"] for f in families[:3]]
    y = np.arange(3)
    other.barh(y, -np.array(losses), height=.48, label="Correct → wrong", color="#b74949")
    other.barh(y, fixes, height=.48, label="Wrong → correct", color="#16796f")
    other.set_yticks(y, ["Static", "Markov", "Forced switch"])
    other.invert_yaxis()
    other.axvline(0, color="#64748b", lw=.8)
    other.set_xlim(-128, 88)
    for yy, (loss, fix) in enumerate(zip(losses, fixes)):
        if loss >= 20:
            other.text(-loss + 4, yy, str(loss), ha="left", va="center", color="white")
        else:
            other.text(-loss - 3, yy, str(loss), ha="right", va="center", color="#963a3a")
        other.text(fix + 3, yy, str(fix), ha="left", va="center", color="#11695f")
    other.set_xticks([-100, -50, 0, 50], ["100 lost", "50 lost", "0", "50 fixed"])
    other.set_xlabel("Episodes changed by fast → slow", labelpad=12)
    other.set_title("Time-scale editing has trade-offs", loc="left", fontsize=11,
                    fontweight="bold", pad=14)
    other.legend(loc="lower center", bbox_to_anchor=(.5, -.24), frameon=False, fontsize=9)
    fig.suptitle("Directly authored HCSN cells: state helps, specialization is conditional",
                 x=.05, ha="left", fontsize=15, fontweight="bold", y=.96)
    fig.text(.05, .90, "No gradient or GPU training. 768 trajectories; 128 shared-noise mirror pairs per family.",
             fontsize=10, color="#475569")
    fig.text(.05, .08, "The router is given the family. Bayes is given the process. Both state-erasure controls score 50%.\n"
             "HCSN fast trails matched EWMA overall; this panel does not establish a general HCSN advantage.",
             fontsize=9, color="#334155", linespacing=1.5)
    fig.text(.05, .025, "Protocol: 6db5d453977a   |   Raw result SHA256: d36b7a08f340…   |   Executed Dec 30, 2026 (America/New_York)",
             fontsize=8, color="#64748b")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=200, facecolor="white")
    print(json.dumps({"output": str(args.output), "source": str(source)}))


if __name__ == "__main__":
    main()
