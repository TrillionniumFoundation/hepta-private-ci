"""Render the recorded first-run outcomes; this script does not fit a model."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def render(digits_path, scale_path, output):
    digits = json.loads(digits_path.read_text())
    scale = json.loads(scale_path.read_text())
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "svg.fonttype": "none"})
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.3))
    colors = ["#9AA6B2", "#386EA8", "#17866E"]
    models = [digits[key] for key in ("initial", "direct_counts_baseline", "final")]
    labels = ["Initial", "Direct counts", "Hierarchical MM"]
    panels = [(axes[0, 0], "mean_nll_float64", 1, "A  Held-out negative log likelihood", "Mean NLL (lower is better)", "{:.4f}"),
              (axes[0, 1], "accuracy", 100, "B  Held-out classification accuracy", "Accuracy (%)", "{:.2f}%")]
    for axis, key, multiplier, title, ylabel, fmt in panels:
        values = [m["test"][key] * multiplier for m in models]
        bars = axis.bar(labels, values, color=colors, width=0.61)
        axis.bar_label(bars, labels=[fmt.format(v) for v in values], padding=6, fontsize=10)
        axis.set(title=title, ylabel=ylabel, ylim=(0, max(values) * 1.22))
        axis.grid(axis="y", alpha=0.16)
        axis.set_axisbelow(True)
    axes[0, 1].text(0.98, 0.94, "Final: 9 fewer correct than direct counts", ha="right",
                    va="top", transform=axes[0, 1].transAxes, fontsize=9, color="#8F4C32")
    gap = [float(Fraction(row["gap"]["mean_upper"])) for row in digits["trace"]]
    x = np.arange(len(gap))
    axes[1, 0].semilogy(x, gap, "o-", color=colors[2], linewidth=2, markersize=6)
    axes[1, 0].axhline(0.1, color="#9C563E", linestyle="--", linewidth=1.4, label="Declared tolerance: 0.1")
    axes[1, 0].annotate("0.09787425", (5, gap[-1]), xytext=(4.2, 0.075),
                        ha="center", color=colors[2], fontweight="bold",
                        arrowprops={"arrowstyle": "-", "color": colors[2], "linewidth": 0.8})
    axes[1, 0].set(title="C  Current-model global gap", xlabel="Accepted updates", ylabel="Mean gap upper bound",
                   xticks=x, ylim=(0.06, 2.6))
    axes[1, 0].legend(frameon=False, loc="upper right", fontsize=9)
    axes[1, 0].grid(alpha=0.16, which="both")
    stages = {s["name"]: s["wall_ns"] / 1e9 for s in scale["stages"]}
    times = [scale["cost_groups"]["full_admission"]["wall_ns"] / 1e9,
             scale["cost_groups"]["sparse_counts_and_gap"]["wall_ns"] / 1e9,
             stages["one_exact_proxy_step"], stages["candidate_exact_proxy_gap_check"]]
    names = ["Full admission", "Sparse counts + gap", "One proxy step", "Proxy-gap check"]
    bars = axes[1, 1].barh(names[::-1], times[::-1], color=[colors[1], colors[1], colors[2], colors[0]], height=0.6)
    axes[1, 1].bar_label(bars, labels=[f"{t:.3f} s" for t in times[::-1]], padding=5)
    axes[1, 1].set(title="D  50,000-token reference: measured costs", xlabel="Single-process wall time (seconds)", xlim=(0, 5.4))
    axes[1, 1].grid(axis="x", alpha=0.16)
    axes[1, 1].set_axisbelow(True)
    fig.suptitle("Finite hierarchical probability fields — recorded first runs", fontsize=16, fontweight="bold", y=0.985)
    fig.text(0.5, 0.945, "Digits: fixed 24-bit gates, 1,347 train / 450 test  |  Scale: 50,000 tokens, 2 components, 256 samples", ha="center", fontsize=10)
    fig.text(0.04, 0.025, "One fixed split; no multi-seed uncertainty estimate. Gap concerns the frozen training objective.\n"
             "Scale run: 8.353 s total, 290 / 1,613 internal nodes active; first run excludes saved-byte adoption. No LLM or multi-device speedup claim.", fontsize=9, color="#465360")
    fig.tight_layout(rect=(0, 0.075, 1, 0.925), w_pad=2.8, h_pad=2.4)
    for extension in ("png", "svg", "pdf"):
        fig.savefig(output / ("hierarchical_first_run_results." + extension), dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--digits", type=Path, required=True)
    parser.add_argument("--scale", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    render(arguments.digits, arguments.scale, arguments.output)
