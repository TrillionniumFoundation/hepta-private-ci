"""Draw the frozen affine qualification; no solver or sampling is rerun."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    root = Path(__file__).parent
    result = root / "results/run_v1"
    summary = json.loads((result / "summary.json").read_text())
    rows = [json.loads((result / r["file"]).read_text()) for r in summary["records"]]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "svg.fonttype": "none"})
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    for ax, row in zip(axes[0], [r for r in rows if r["name"].startswith("renewal_sampling_")]):
        probability, empirical = np.array(row["probabilities"]), np.array(row["empirical_probabilities"])
        n = np.arange(len(probability))
        ax.bar(n-.18, probability, width=.36, color="#2667a0", label="Exact finite sum")
        ax.bar(n+.18, empirical, width=.36, color="#e29a48", label="200,000 renewal samples")
        ax.set(xlabel="Number of events by T = 1", ylabel="Probability",
               title=f"Count law: relative drift {row['parameters'][2]:+.2f}", xticks=n)
        ax.legend(fontsize=9)
    mesh = [r for r in rows if r["name"].startswith("mesh_") and r["passed"]]
    ax = axes[1, 0]
    for key, label, marker in (("count_error", "Mean count error", "o"),
                               ("rate_error", "Intensity error", "s")):
        ax.loglog([r["steps"] for r in mesh], [r[key] for r in mesh], marker=marker, label=label)
    ax.set(xlabel="Finite-grid time steps (256 spatial nodes)", ylabel="Absolute error",
           title="All five retained discretization diagnostics")
    ax.legend(fontsize=9)
    ax.grid(alpha=.2, which="both")
    ax = axes[1, 1]
    precision = [r for r in rows if r["name"].startswith("precision_")]
    for output, marker in (("mean_count", "o"), ("intensity", "s"), ("variance", "^")):
        errors = [max(abs(r["actual"]["gradients"][output][k]-v)
                      for k, v in r["reference_gradients"][output].items()) for r in precision]
        ax.semilogy(range(1, len(errors)+1), np.maximum(errors, 1e-18), marker=marker,
                    linewidth=1, markersize=4, label=output.replace("_", " "))
    ax.set(xlabel="Frozen parameter case", ylabel="Maximum error over six derivatives",
           title="270 analytic derivatives vs 60-digit reference", xticks=range(1, 16, 2))
    ax.legend(fontsize=9)
    ax.grid(alpha=.2)
    ax.text(.02, .02, "Display floor: 1e-18", transform=ax.transAxes, fontsize=8, color="#555555")
    fig.suptitle("Affine HCSN renewal law: count, state and continuous refractory time", fontsize=14)
    fig.savefig(root / "qualification.png", dpi=190)
    fig.savefig(root / "qualification.svg")
    plt.close(fig)


if __name__ == "__main__":
    main()
