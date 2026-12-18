"""Plot original Natural36 summaries without models, sampling, or new metrics."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

EXPECTED = "86facfde1fb698b71768d0862239fb775e2279f433b0d3295bfa5c72d60b9819"
SEEDS = (1011101, 1011102, 1011103)
STEPS = (1, 7, 25)
FIELDS = ("standardized_mse", "raw_target_cosine_valid_mean")
COLORS = {"mean": "#165DAD", "sampled": "#BC4B2B"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.result.read_bytes()
    if len(raw) != 83278 or hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("Original result bytes differ")
    result = json.loads(raw)
    if not result["complete"] or len(result["rows"]) != 36:
        raise ValueError("Incomplete original result")
    args.output.mkdir(parents=True, exist_ok=True)
    rows = {(r["seed"], r["posterior"], r["context"], r["steps"]): r
            for r in result["rows"]}
    baseline = {r["name"]: r for r in result["baseline_rows"]}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.9))
    table = []
    for posterior in ("mean", "sampled"):
        for ax, field in zip(axes, FIELDS):
            series = [[rows[(seed, posterior, "matched", steps)][field]
                       for steps in STEPS] for seed in SEEDS]
            averages = [sum(values) / 3 for values in zip(*series)]
            for seed_values in series:
                ax.plot([2, 14, 50], seed_values, color=COLORS[posterior],
                        alpha=0.23, linewidth=1, marker=".", markersize=4)
            ax.plot([2, 14, 50], averages, color=COLORS[posterior],
                    linewidth=2.1, marker="o", markersize=6,
                    label=posterior + " posterior: three-draw mean")
            for steps, value in zip(STEPS, averages):
                table.append({"posterior": posterior, "steps": steps,
                              "batch_nfe": 2 * steps, "field": field, "mean": value})
        for seed in SEEDS:
            if any(rows[(seed, posterior, "matched", steps)]["recall_at_1"] != 1
                   for steps in STEPS):
                raise ValueError("Original matched retrieval scope differs")
    axes[0].axhline(baseline["standardized_zero"]["standardized_mse"],
                   color="#454B50", linestyle="--", linewidth=1,
                   label="standardized-zero baseline")
    axes[0].axhline(sum(baseline["initial_noise_seed" + str(s)]["standardized_mse"]
                       for s in SEEDS) / 3,
                   color="#888888", linestyle=":", linewidth=1.3,
                   label="three initial-noise draws: mean")
    axes[0].set_yscale("log")
    axes[0].set_ylim(0.82, 9)
    axes[0].set_yticks([1, 2, 4, 8], labels=["1", "2", "4", "8"])
    axes[0].set_ylabel("Standardized feature MSE (lower is better)")
    axes[0].set_title("Fidelity remains sensitive to the metric")
    axes[1].set_ylim(0.795, 0.9)
    axes[1].set_ylabel("Raw target-feature cosine (higher is better)")
    axes[1].set_title("Seven to 25 steps gives little mean cosine gain")
    for ax in axes:
        ax.set_xscale("log")
        ax.set_xticks([2, 14, 50], labels=["2", "14", "50"])
        ax.set_xlabel("Flow evaluations per batch, including both CFG calls")
        ax.grid(alpha=0.15)
        ax.legend(frameon=False, fontsize=8.5, loc="best")
    fig.suptitle("Natural36: saved feature fidelity versus recorded flow cost",
                 fontsize=16, fontweight="bold", y=0.98)
    fig.text(0.5, 0.06,
             "Eight fixed images; three fixed noise draws; matched context. Thin lines show every draw.\n"
             "R@1 is 1.0 for all 18 matched runs. Lines connect separate step grids, not trajectory prefixes.\n"
             "No confidence interval, model selection, pixel quality or held-out population claim.",
             ha="center", va="center", fontsize=9, color="#4A5055")
    fig.subplots_adjust(top=0.83, bottom=0.23, left=0.075, right=0.97, wspace=0.25)
    for extension in ("png", "svg"):
        fig.savefig(args.output / ("Natural36_Quality_vs_Compute_20261217." + extension),
                    dpi=180, metadata={"Description": "Read-only original result " + EXPECTED})
    plt.close(fig)
    receipt = {"original_result_sha256": EXPECTED, "rows": 36, "plotted_rows": 18,
               "all_three_draws_included": True, "new_model_calls": 0,
               "new_rng_calls": 0, "new_metric_arrays_computed": False,
               "inferential_statistics": False, "summary_values": table}
    (args.output / "plot_provenance.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in receipt.items() if k != "summary_values"}))


if __name__ == "__main__":
    main()
