"""Render the frozen actual-model outcomes without fitting or model calls."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def draw(result_path, output):
    result_path, output = Path(result_path), Path(output)
    result = json.loads(result_path.read_text())
    if not result["complete"] or not result["final_parent_restored"]:
        raise ValueError("completed, restored evaluation required")
    output.mkdir(parents=True, exist_ok=False)
    arms = result["arms"]
    labels = ["Design 0.951\n(primary)", "LP construction", "Archived kappa=10"]
    if [arm["id"] for arm in arms] != ["design951", "lp", "kappa10"]:
        raise ValueError("frozen candidate order differs")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    figure, axes = plt.subplots(1, 2, figsize=(11.3, 4.3), gridspec_kw={"width_ratios": [1.55, 1]})
    x = np.arange(3)
    for offset, panel, color, legend in [(-.19, "exposed96", "#337EA9", "Exposed 96"),
                                         (.19, "fresh64", "#D97924", "New 64")]:
        values = [arm["metrics"][panel]["mean_nll_change"] for arm in arms]
        bars = axes[0].bar(x + offset, values, width=.36, color=color, label=legend)
        axes[0].bar_label(bars, labels=[f"{value:.3f}" if abs(value) >= .001 else "" for value in values],
                          padding=4, fontsize=9)
        for position, value in zip(x + offset, values):
            if abs(value) < .001:
                axes[0].text(position, .12, "~0", ha="center", va="bottom", fontsize=9)
    gate = result["scientific_gates"]["fresh64_mean_nll_increase_max"]
    axes[0].axhline(gate, color="#222222", linestyle="--", linewidth=1.2)
    axes[0].text(.02, .10, "Acceptance: increase <= 0.01", transform=axes[0].transAxes, fontsize=9)
    axes[0].set(xticks=x, xticklabels=labels, ylabel="Mean NLL change (nats)", ylim=(-.27, 4.45),
                title="A   Quality after actual weight installation")
    axes[0].legend(frameon=False, loc="upper left")
    protection = [arm["metrics"]["protection"]["max_logit_drift"] * 1e6 for arm in arms]
    bars = axes[1].bar(x, protection, color=["#337EA9", "#D97924", "#6B5D9E"], width=.62)
    axes[1].bar_label(bars, labels=[f"{value:.2f}" for value in protection], padding=4, fontsize=9)
    limit = result["scientific_gates"]["protection_max_logit_drift"] * 1e6
    axes[1].axhline(limit, color="#222222", linestyle="--", linewidth=1.2)
    axes[1].text(.03, .61, "Acceptance: <= 10", transform=axes[1].transAxes, fontsize=9)
    axes[1].set(xticks=x, xticklabels=labels, ylabel="Max protection logit change (x 1e-6)",
                ylim=(0, 16.8), title="B   Actual F32 protection")
    for axis in axes:
        axis.grid(axis="y", color="#DDDDDD", linewidth=.6, zorder=0)
        axis.set_axisbelow(True)
        axis.tick_params(axis="x", length=0, labelsize=9)
    figure.suptitle("Frozen three-arm Pythia-14M evaluation", x=.055, ha="left", fontsize=15, fontweight="bold")
    figure.text(.055, .012, "All three target paths exceed 0.95. All three new64 quality gates fail. Parent restored after every arm.", fontsize=9)
    figure.tight_layout(rect=(.025, .065, 1, .93), w_pad=2.6)
    for suffix in ("svg", "png"):
        target = output / ("FRESH64_ACTUAL_RESULTS." + suffix)
        figure.savefig(target, dpi=180,
                       metadata={"Title": "Frozen Pythia-14M evaluation"} if suffix == "svg" else None)
        if suffix == "svg":
            target.write_text("\n".join(line.rstrip() for line in target.read_text().splitlines()) + "\n")
    plt.close(figure)
    receipt = dict(source_result_sha256=hashlib.sha256(result_path.read_bytes()).hexdigest(),
                   source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   matplotlib_version=matplotlib.__version__, candidate_refits=0, svg_whitespace_normalized=True,
                   visualized_arms=[arm["id"] for arm in arms], scientific_success=result["scientific_success"])
    (output / "FIGURE_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    draw(args.results, args.output)
