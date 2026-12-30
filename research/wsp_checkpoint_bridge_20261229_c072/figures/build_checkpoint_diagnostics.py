"""Plot fixed checkpoint summaries without model execution or fitting."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PINS = {
    "native_cached_price/RESULT.public.json": "a14301db83cce150c6323f3914e4ce878fd3f4670e5b1ed54cd6fb77205bed66",
    "option_state_anova/RESULT.public.json": "3a1d71e97f1e7fceee2c8fc49b40008b334e425daab319907e3e612245b9ba18",
    "linear_capacity_diagnostic/RESULT.public.json": "0cc65d484c2ffe91997b3404588875d58a44996ed27479cc0ac8356e889b0880",
}


def run(root, output):
    data = []
    for name, expected in PINS.items():
        raw = (root / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("INPUT_SHA_MISMATCH: " + name)
        data.append(json.loads(raw))
    price, anova, capacity = data
    metrics = [price["baseline"][key]["raw_metrics_torch_full_cached_PRICE"] for key in ("parent", "child")]
    metrics += [row["raw_metrics_torch_full_cached_PRICE"] for row in price["candidate_records"]]
    assert all(row["hits"] == 1 and row["n"] == 32 for row in metrics)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "savefig.facecolor": "white"})
    blue, orange, teal, grey = "#2864AD", "#CB592E", "#168B85", "#657485"
    fig, axs = plt.subplots(2, 2, figsize=(13.8, 11.5))
    fig.subplots_adjust(left=.085, right=.96, top=.875, bottom=.25, hspace=.65, wspace=.48)
    fig.suptitle("HeptaTrader checkpoint diagnostics", fontsize=22, x=.085, ha="left", y=.972)
    fig.text(.085, .924, "32 historical training observations · fixed checkpoint identities · original edit budgets", fontsize=12, color=grey)
    ax = axs[0, 0]
    x = np.arange(7)
    counts = anova["original_classification_counts"]
    target, pred = counts["target_counts"], counts["child"]["captured_prediction_counts"]
    ax.bar(x-.19, target, .36, color=blue, label="Observed label")
    ax.bar(x+.19, pred, .36, color=orange, label="Child prediction")
    for positions, values in ((x-.19, target), (x+.19, pred)):
        for xpos, value in zip(positions, values):
            ax.text(xpos, value+.45, str(value), ha="center", fontsize=10)
    ax.set(title="A  Label and prediction counts", xlabel="Original price-bin class", ylabel="Rows", ylim=(0, 23))
    ax.set_xticks(x)
    ax.legend(frameon=False, fontsize=10)
    ax = axs[0, 1]
    names = ["Parent", "Child", "Direct / no protection", "NSGD / no protection", "Direct / protection", "NSGD / protection"]
    for y, (metric, color) in enumerate(zip(metrics, [grey, grey, teal, blue, teal, blue])):
        ax.scatter(metric["ce"], y, color=color, s=55, zorder=3)
        ax.annotate(f"{metric['ce']:.6f}", (metric["ce"], y), xytext=(7, 0), textcoords="offset points", va="center", fontsize=9)
    ax.set_yticks(range(6), names, fontsize=10)
    ax.set_ylim(5.6, -.65)
    ax.set_xlim(2.336, 2.361)
    ax.set_xticks([2.34, 2.35, 2.36])
    ax.set(title="B  Actual Torch CPU cached PRICE", xlabel="Cross entropy (lower is better)")
    ax.text(.02, -.29, "Every configuration: 1/32 correct\nNSGD: frozen squared-loss seed 0; same support and budget", transform=ax.transAxes, fontsize=9, color=grey)
    ax.grid(axis="x", alpha=.18)
    ax = axs[1, 0]
    fixed = [100*anova["feature_decompositions"]["child"]["fixed_option_mean_fraction"],
             100*anova["logit_decompositions"]["child_h3__child_head"]["fixed_option_mean_fraction"]]
    dynamic = [100-v for v in fixed]
    ax.barh([1, 0], fixed, color=orange, label="Fixed option mean")
    ax.barh([1, 0], dynamic, left=fixed, color=blue, label="Row-dependent residual")
    for y, f, d in zip([1, 0], fixed, dynamic):
        ax.text(f/2, y, f"{f:.2f}%", ha="center", va="center", color="white", weight="bold")
        ax.text(f+d/2, y, f"{d:.2f}%", ha="center", va="center", color="white", weight="bold")
    ax.set_yticks([1, 0], ["Child h3", "Child logits"])
    ax.set(title="C  Empirical centered-energy decomposition", xlabel="Share of centered squared energy (%)", xlim=(0, 100), ylim=(-.7, 1.7))
    ax.legend(frameon=False, fontsize=9, loc="upper left", bbox_to_anchor=(0, -.23), ncol=2)
    ax.text(0, -.47, "The mean includes average state, text, position and interactions.\nThis decomposition does not identify their causal contributions.", transform=ax.transAxes, fontsize=9, color=grey)
    ax = axs[1, 1]
    costs = [anova["fixed_mean_annihilation_cost"]["distance_to_original_admissible_radius_ratio"], capacity["head_budget_excess_factor"]]
    for y, ratio in zip([1, 0], costs):
        ax.plot([1, ratio], [y, y], color=orange, linewidth=3)
        ax.scatter(ratio, y, color=orange, s=60, zorder=3)
        ax.annotate(f"{ratio:,.2f} ×", (ratio, y), xytext=(0, 11), textcoords="offset points", ha="center", fontsize=10)
    ax.axvline(1, color=teal, linestyle="--", linewidth=1.4)
    ax.set_xscale("log")
    ax.set_xlim(.45, 2e9)
    ax.set_ylim(-.65, 1.65)
    ax.set_yticks([1, 0], ["Annihilate fixed mean", "Interpolate fixed logits"], fontsize=10)
    ax.set(title="D  Cost of two distinct numerical targets", xlabel="Distance / original head radius (log scale)")
    ax.text(.01, -.29, "Dashed line: original budget\nThese are distinct fixed targets, not minimum classification costs.", transform=ax.transAxes, fontsize=9, color=grey)
    ax.grid(axis="x", alpha=.18)
    fig.text(.085, .047, "Sources: SHA-pinned native_cached_price, option_state_anova and linear_capacity_diagnostic results.\nAll rows were previously exposed. Cached PRICE, empirical decomposition and head-only interpolation have separate scopes.", fontsize=9, color=grey)
    output.mkdir(parents=True, exist_ok=True)
    destination = output / "Hepta_WSP_Checkpoint_Diagnostics_20261229.png"
    fig.savefig(destination, dpi=180)
    plt.close(fig)
    result = {"schema": "hepta.fixed-checkpoint-summary-figure.v1", "input_sha256": PINS,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "figure_filename": destination.name, "figure_bytes": destination.stat().st_size,
              "figure_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
              "new_model_forwards": 0, "new_fitting_steps": 0, "new_observations": 0,
              "matplotlib_version": matplotlib.__version__, "numpy_version": np.__version__}
    (output / "CHECKPOINT_FIGURE_MANIFEST.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    run(arguments.root, arguments.output)
