"""Plot all fixed parent/projection comparisons without selecting an arm."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot(source, destination):
    data = json.loads(source.read_text())
    rows = data["evaluation_rows"]
    y = np.arange(len(rows))
    figure, axis = plt.subplots(figsize=(13, 10))
    for offset, key, label, color in ((-.25,"original_ce","Parent output","#536B85"),
                                    (0,"numeric_ce","Preserve known numeric coordinates","#5AAA95"),
                                    (.25,"all_ce","Also preserve known text characters","#CF8635")):
        values = [float(row[key]) for row in rows]
        bars = axis.barh(y+offset, values, height=.23, color=color, label=label)
        axis.bar_label(bars, labels=[f"{v:.3f}" for v in values], fontsize=8, padding=3)
    axis.set_yticks(y, [row["parent"].replace("_", " ") for row in rows])
    axis.invert_yaxis()
    axis.set_xlim(0, 1)
    axis.set_xlabel("Decoded joint certainty equivalent, before the common modeled fee")
    axis.grid(axis="x", alpha=.18)
    axis.set_axisbelow(True)
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.01), ncol=3, fontsize=8.5, frameon=False)
    axis.spines[["top","right"]].set_visible(False)
    figure.suptitle("Observed boundaries repair known content; missing numeric predictions stay fixed", fontsize=14)
    figure.text(.02,.015,"30 fixed variants; 1,920 retained payloads; eight repeatedly studied evaluation packets.\n"
                "Known numeric mismatches fall to zero. Exact captions: 1/8 for centered direct MSE + all, 0/8 for the others.\n"
                "CE is a file-reconstruction measure here, not a validated semantic or perceptual score.", fontsize=10)
    figure.tight_layout(rect=[0,.085,1,.92])
    destination.mkdir(parents=True, exist_ok=True)
    for extension in ("png","svg","pdf"):
        figure.savefig(destination/f"Hepta_NDU_Observed_Boundaries_20261219.{extension}", dpi=180, bbox_inches="tight")
    plt.close(figure)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args=parser.parse_args()
    plot(args.source, args.output)
