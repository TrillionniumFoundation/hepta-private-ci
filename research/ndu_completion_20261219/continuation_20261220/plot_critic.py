"""Plot retained diagnostic values without fitting or selecting any model."""

import csv
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "generative_controller/critic_semantic_audit_20261220"


def main():
    source_paths = [SOURCE / "profiled_results/GROUPS.csv",
                    SOURCE / "results/CRITIC_GROUPS.csv",
                    SOURCE / "profiled_results/SUMMARY.json"]
    fitted = list(csv.DictReader(source_paths[0].open()))
    original = list(csv.DictReader(source_paths[1].open()))
    summary = json.loads(source_paths[2].read_text())
    data = []
    for action in ("initial", "refine"):
        row = {"head": action}
        for arm in ("original_ridge", "profiled_intercept"):
            matches = [x for x in fitted if x["group"] == "sealed_test"
                       and x["action_head"] == action and x["arm"] == arm]
            if len(matches) != 1:
                raise ValueError("nonunique retained diagnostic cell")
            row[arm] = float(matches[0]["moment_rmse"])
        matches = [x for x in original if x["group"] == "sealed_test"
                   and x["action"] == action
                   and x["candidate"] == summary["original_candidate"]]
        if len(matches) != 1:
            raise ValueError("nonunique constant baseline cell")
        row["train_constant"] = float(matches[0]["train_constant_rmse"])
        data.append(row)
    target = HERE / "figures"
    target.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none", "pdf.fonttype": 42})
    fig, ax = plt.subplots(figsize=(9, 5.7))
    fig.subplots_adjust(top=.73, bottom=.23, left=.11, right=.97)
    colors = ("#CB6B3F", "#147D79", "#89929E")
    labels = ("Original ridge", "Profiled intercept", "Train-mean baseline")
    keys = ("original_ridge", "profiled_intercept", "train_constant")
    centers, width = np.arange(2), .23
    for index, (key, label, color) in enumerate(zip(keys, labels, colors)):
        values = [row[key] for row in data]
        bars = ax.bar(centers + (index - 1) * width, values,
                      width=width * .9, color=color, label=label, zorder=3)
        ax.bar_label(bars, labels=[f"{v:.4f}" for v in values], padding=5, fontsize=10)
    ax.set_xticks(centers, ("Stop / initial head", "Refinement head"))
    ax.set_ylabel("Exponential-moment RMSE")
    ax.set_ylim(0, .145)
    ax.grid(axis="y", color="#E1E6EA", zorder=0)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, 1.22), ncol=3,
              frameon=False, fontsize=10)
    fig.text(.11, .94, "Correcting the critic's intercept penalty", fontsize=18,
             fontweight="bold", color="#18334A")
    fig.text(.11, .88, "Retrospective test split: 32 captions from 4 participants",
             fontsize=11, color="#4C5C69")
    fig.text(.11, .11, "Action changes: 0 / 96 contexts. Semantic gain: 0.",
             fontsize=12, fontweight="bold", color="#18334A")
    fig.text(.11, .055, "Already revealed development data; point diagnostics, no new generalization claim.\n"
             "Two heads fitted on the original 32 training examples with fixed slope ridge = 1.",
             fontsize=9, color="#4C5C69")
    for suffix in ("png", "svg", "pdf"):
        fig.savefig(target / ("Critic_Moment_Repair." + suffix), dpi=180,
                    facecolor="white")
    plt.close(fig)
    report = {"scope": "Retained retrospective diagnostics; no new fit or model call.",
              "data": data, "changed_actions": summary["changed_actions_all_96"],
              "sources": {str(p.relative_to(HERE.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in source_paths},
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (target / "FIGURE_SOURCES.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"figures": 3, "heads": len(data), "fitting_performed": False}))


if __name__ == "__main__":
    main()
