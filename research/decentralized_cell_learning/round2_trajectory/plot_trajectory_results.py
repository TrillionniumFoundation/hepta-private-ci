"""Render independent frozen cohorts without pooling their task populations."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot(source, output):
    records = json.loads(source.read_bytes())["studies"]
    names, y = [r["name"] for r in records], np.arange(len(records))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 3, figsize=(13.4, 6.5), sharey=True,
                            gridspec_kw={"width_ratios": [1.45, .75, 1.15]})
    for offset, arm, color in ((-.15, "parent", "#9AA8B5"), (.15, "candidate", "#32658C")):
        values = [100*r["scores"][arm]["future"]["correct"]/r["scores"][arm]["future"]["total"] for r in records]
        axes[0].barh(y+offset, values, height=.28, color=color, label=arm.capitalize())
    axes[0].set_yticks(y, names)
    axes[0].set(xlim=(0, 110), xlabel="Future-task accuracy (%)")
    axes[0].legend(loc="lower left", bbox_to_anchor=(0, 1.005),
                   ncol=2, frameon=False, fontsize=9, borderaxespad=0)
    regressions = [r["retention_regressions"] for r in records]
    axes[1].barh(y, regressions, height=.5, color=["#B6604D" if n else "#4A856B" for n in regressions])
    for i, value in enumerate(regressions):
        axes[1].text(value+.25, i, str(value), va="center", fontweight="bold")
    axes[1].set(xlim=(0, 13), xticks=[0, 4, 8, 12], xlabel="Previously correct tasks lost")
    values = [100*r["actual_tool_correct_outcomes"]/r["next_use_total"] for r in records]
    axes[2].barh(y, values, height=.5, color=["#4A856B" if r["decision"] == "Selection" else "#9AA8B5" for r in records])
    for i, r in enumerate(records):
        axes[2].text(values[i]+1.7, i, f"{r['actual_tool_correct_outcomes']}/{r['next_use_total']}", va="center")
    axes[2].set(xlim=(0, 123), xlabel="Actual subsequent tool outcomes (%)")
    for ax, title in zip(axes, ("Frozen future comparison", "Retention gate", "Selected head in real use")):
        ax.set_title(title, loc="left", fontweight="bold", pad=32)
        ax.set_axisbelow(True)
        ax.grid(axis="x", alpha=.18)
        for boundary in (.5, 3.5, 4.5):
            ax.axhline(boundary, color="#DCE2E7", linewidth=.8)
    for ax in (axes[0], axes[2]):
        ax.set_xticks([0, 25, 50, 75, 100])
    axes[0].invert_yaxis()
    fig.suptitle("Observed agent trajectories → native heads → actual tool execution", x=.05,
                 ha="left", fontsize=17, fontweight="bold")
    fig.text(.05, .09, "Right panel: gray = NoUpdate, parent retained; green = candidate selected locally. Each row is its own frozen comparison.", fontsize=9)
    fig.text(.05, .06, "Task templates differ across V1–V4; later methods respond to earlier failures. Lexical control is perfect on V2–V4.", fontsize=9)
    fig.text(.05, .03, "Operator-controlled tool grammar; no independent-user or foundation-model capability claim.", fontsize=9)
    fig.subplots_adjust(left=.205, right=.98, top=.85, bottom=.20, wspace=.31)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    plot(args.source, args.destination)
