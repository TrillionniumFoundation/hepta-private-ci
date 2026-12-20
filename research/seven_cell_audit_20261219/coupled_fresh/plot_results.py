"""Plot the frozen descriptive result, with every seed visible."""

import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    if result["schema"] != "hepta.coupled-fresh-result.v1":
        raise ValueError("expected the frozen study result")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    arms = ["frozen", "independent8", "independent36", "coupled8"]
    labels = ["Frozen", "Independent 8", "Independent 36", "Coupled 8", "Uniform 0.5"]
    colors = ["#ADB5BD", "#8198B0", "#385C7D", "#178F82", "#C18A34"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
    fig, axes = plt.subplots(
        1, 2, figsize=(12, 5.2), gridspec_kw={"width_ratios": [1, 1.18]}
    )
    fig.patch.set_facecolor("#FAFBFC")
    values = [result["mean_nll"][a] for a in arms] + [math.log(2)]
    axes[0].barh(labels, values, color=colors, height=0.55)
    axes[0].invert_yaxis()
    axes[0].set_xlim(0, max(values) * 1.18)
    axes[0].set_xlabel("Confirmation NLL (lower is better)")
    axes[0].set_title("Equal-weight mean across 8 seeds", loc="left", weight="bold")
    for i, value in enumerate(values):
        axes[0].text(value + 0.018, i, f"{value:.4f}", va="center")
    rows = result["by_seed"]
    delta = [r["primary_delta"] for r in rows]
    y = list(range(len(rows)))
    axes[1].barh(
        y, delta, color=["#178F82" if d < 0 else "#D07145" for d in delta], height=0.6
    )
    axes[1].set_yticks(y, [str(r["seed"]) for r in rows])
    axes[1].invert_yaxis()
    axes[1].axvline(0, color="#5D6873", linewidth=0.9)
    axes[1].set_xlim(min(delta) * 1.15, max(delta) + 0.03)
    axes[1].xaxis.set_major_locator(MaxNLocator(5))
    axes[1].set_xlabel("NLL difference: coupled minus independent 36")
    axes[1].set_title(
        "Primary comparison: 6 improved, 2 worse", loc="left", weight="bold"
    )
    for ax in axes:
        ax.set_facecolor("#FAFBFC")
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="x", alpha=0.15)
        ax.set_axisbelow(True)
    fig.suptitle(
        "Shared loss for MEM / PRED: fresh one-adoption study",
        x=0.06,
        ha="left",
        fontsize=16,
        weight="bold",
    )
    fig.text(
        0.06,
        0.025,
        "24 cases within 8 seeds; primary training dense MAC differs by 0.0369%. Uniform is a post-hoc reference.\nAll raw methods have worse mean NLL than uniform; relative improvement is not predictive adequacy.",
        fontsize=10,
        color="#4E5963",
    )
    fig.subplots_adjust(left=0.14, right=0.96, top=0.82, bottom=0.23, wspace=0.48)
    fig.savefig(args.output, dpi=190, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    main()
