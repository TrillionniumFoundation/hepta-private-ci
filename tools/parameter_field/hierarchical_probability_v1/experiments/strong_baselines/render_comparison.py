"""Plot existing first-run results only; no fitting or parameter search."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def render(original, followup, output):
    original = json.loads(original.read_text())
    followup = json.loads(followup.read_text())
    rows = [
        ("Direct counts\n8 fixed gates", original["direct_counts_baseline"]["test"]["mean_nll_float64"],
         original["direct_counts_baseline"]["test"]["accuracy"] * 100),
        ("Hierarchical field\n8 fixed gates", original["final"]["test"]["mean_nll_float64"],
         original["final"]["test"]["accuracy"] * 100),
        ("Softmax\n8 same fixed gates", followup["models"]["same_gates_softmax"]["test"]["mean_nll"],
         followup["models"]["same_gates_softmax"]["test"]["accuracy"] * 100),
        ("Softmax\n64 pixel features", followup["models"]["pixels_softmax"]["test"]["mean_nll"],
         followup["models"]["pixels_softmax"]["test"]["accuracy"] * 100),
    ]
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.7))
    colors = ["#8C9AA8", "#187C6E", "#376EAC", "#374866"]
    labels = [row[0] for row in rows]
    for axis, index, title, ylabel in (
        (axes[0], 1, "Held-out negative log likelihood", "Mean NLL (lower is better)"),
        (axes[1], 2, "Held-out classification accuracy", "Accuracy (%)"),
    ):
        values = [row[index] for row in rows]
        bars = axis.bar(range(4), values, color=colors, width=0.62)
        text = [f"{v:.4f}" if index == 1 else f"{v:.2f}%" for v in values]
        axis.bar_label(bars, labels=text, padding=6, fontsize=11)
        axis.set_xticks(range(4), labels)
        axis.set(title=title, ylabel=ylabel, ylim=(0, 2.25 if index == 1 else 112))
        axis.grid(axis="y", alpha=0.17)
        axis.set_axisbelow(True)
    fig.suptitle("Frozen digits split: verified field and stronger baselines", fontsize=16, fontweight="bold", y=0.98)
    fig.text(0.5, 0.91, "1,347 training / 450 test examples  |  One fit per added baseline, fixed C=1, no tuning", ha="center")
    fig.text(0.04, 0.025,
             "The follow-up was declared after the original field experiment. All models use the same frozen split.\n"
             "The softmax models have different parameter constraints and arithmetic; these results do not compare full pipeline costs.\n"
             "This benchmark supports numerical correctness of the field solver, but provides no quality advantage over the stronger baselines.",
             fontsize=9, color="#455463")
    fig.tight_layout(rect=(0.01, 0.14, 0.99, 0.89), w_pad=3)
    for extension in ("png", "svg", "pdf"):
        fig.savefig(output / ("digits_strong_baseline_comparison." + extension), dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--followup", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    render(arguments.original, arguments.followup, arguments.output)
