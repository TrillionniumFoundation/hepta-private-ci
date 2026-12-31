"""Plot the fixed recorded panel. Does not import a model or execute a forward."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


METHODS = [
    ("hcsn_mix", "HCSN adaptive mixture"),
    ("hcsn_fast", "HCSN fast"),
    ("hcsn_slow", "HCSN slow"),
    ("hcsn_equal", "HCSN equal mixture"),
    ("ewma_mix", "EWMA adaptive mixture"),
    ("ewma_fast", "EWMA fast"),
    ("ewma_slow", "EWMA slow"),
    ("ewma_equal", "EWMA equal mixture"),
    ("unknown_bayes", "Unknown-parameter HMM bank"),
    ("last", "Last observation"),
    ("majority", "Past majority"),
    ("uniform", "Uniform probability"),
]


def main(source, output):
    data = json.loads(Path(source).read_text())
    assert data["episodes"] == 768 and data["observed_events"] == 49152
    assert all(data["checks"].values())
    rows = data["tables"]["all"]
    colors = ["#117c83" if k.startswith("hcsn") else
              "#d68b36" if k.startswith("ewma") else
              "#5e5aa3" if k == "unknown_bayes" else "#a3aab5" for k, _ in METHODS]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "axes.labelcolor": "#243447",
                         "text.color": "#243447", "xtick.color": "#43566b",
                         "ytick.color": "#43566b", "savefig.facecolor": "white"})
    fig = plt.figure(figsize=(15, 11.2), layout="constrained")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.45, 1])
    loss_ax, acc_ax, delta_ax = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
    y = np.arange(len(METHODS))
    losses = [rows[k]["mean_log_loss_per_observation"] for k, _ in METHODS]
    accuracy = [rows[k]["terminal_accuracy"] for k, _ in METHODS]
    loss_ax.barh(y, losses, color=colors, height=.64)
    loss_ax.set_yticks(y, [label for _, label in METHODS])
    loss_ax.invert_yaxis()
    loss_ax.set_xlim(0, 1.32)
    loss_ax.set_title("A. Next-observation prediction", loc="left", pad=16)
    loss_ax.set_xlabel("Mean log-loss (nats / observation; lower is better)")
    loss_ax.xaxis.grid(True, alpha=.16)
    loss_ax.set_axisbelow(True)
    for i, value in enumerate(losses):
        loss_ax.text(value+.018, i, f"{value:.4f}", va="center", fontsize=9)
    acc_ax.barh(y, accuracy, color=colors, height=.64)
    acc_ax.set_yticks(y, ["" for _ in METHODS])
    acc_ax.invert_yaxis()
    acc_ax.set_xlim(0, 1.06)
    acc_ax.set_title("B. Terminal hidden-state judgement", loc="left", pad=16)
    acc_ax.set_xlabel("Accuracy (correct episodes / 768; higher is better)")
    acc_ax.xaxis.grid(True, alpha=.16)
    acc_ax.set_axisbelow(True)
    for i, (key, _) in enumerate(METHODS):
        row = rows[key]
        acc_ax.text(accuracy[i]+.012, i,
                    f"{row['terminal_correct']}/768  ({100*accuracy[i]:.1f}%)",
                    va="center", fontsize=9)
    x = np.arange(24)
    for key, label, color, marker in [
        ("hcsn_fast", "HCSN mix - HCSN fast", "#117c83", "o"),
        ("ewma_mix", "HCSN mix - EWMA mix", "#d68b36", "s"),
        ("unknown_bayes", "HCSN mix - HMM bank", "#5e5aa3", "^")]:
        values = [data["tables"][f"s{i:02d}"]["hcsn_mix"]["mean_log_loss_per_observation"]
                  - data["tables"][f"s{i:02d}"][key]["mean_log_loss_per_observation"] for i in x]
        delta_ax.plot(x, values, color=color, marker=marker, lw=1.25, ms=4.7, label=label)
    delta_ax.axhline(0, color="#526171", lw=1)
    for cut in (17.5, 19.5, 21.5):
        delta_ax.axvline(cut, color="#8795a5", lw=.8, ls=":")
    delta_ax.set_xticks(x, [f"s{i:02d}" for i in x], rotation=45, ha="right")
    delta_ax.set_xlim(-.5, 23.5)
    delta_ax.set_title("C. All 24 scenarios: prediction-loss differences", loc="left", pad=16)
    delta_ax.set_ylabel("Difference in mean log-loss\nBelow zero favors HCSN mix")
    delta_ax.set_xlabel("s00-17: stationary grid   |   s18-19: forced switch   |   s20-21: hazard shift   |   s22-23: reliability shift")
    delta_ax.yaxis.grid(True, alpha=.16)
    delta_ax.legend(loc="lower left", ncols=3, fontsize=9, frameon=True, framealpha=.9)
    fig.suptitle("Directly authored HCSN cells: composition without task-family labels\n"
                 "Fixed protocol 8085f98  |  384 mirror pairs  |  49,152 observations",
                 fontsize=16, fontweight="bold")
    fig.supxlabel("Descriptive fixed-panel results. Same score map does not ensure equal calibration. "
                  "HMM hypotheses do not receive the true parameters.\n"
                  "Original ENOSPC failure is retained; recovery uses identical sources, weights and seeds. "
                  "Gate adaptation is online state, not a persistent model edit.", fontsize=9)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path(__file__).parent/"results/QUALIFICATION.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.input, args.output)
