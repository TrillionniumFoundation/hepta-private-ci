"""Read-only plots of all retained cases; does not import the scientific model."""

import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent


def forecast_rmse(record):
    values = [x["boundary_rmse"] for x in record["heldout"]]
    return float(np.sqrt(np.mean(np.square(values))))


def main():
    summary = json.loads((ROOT / "run_v1/summary.json").read_text())
    raw = json.loads(gzip.decompress((ROOT / "run_v1/raw_data.json.gz").read_bytes()))
    protocol = json.loads((ROOT / "protocol.json").read_text())
    noise_levels = protocol["boundary_noise_std"]
    seeds = protocol["adam"]["seeds"]
    metrics = [
        ("maximum_parameter_error", "Maximum controller-parameter error"),
        ("training_boundary_rmse", "Training boundary RMSE"),
        ("heldout_combined", "New-input boundary RMSE (32 steps)"),
        ("fit_seconds", "Measured fit time (seconds)"),
    ]
    plt.rcParams.update({"font.size": 11, "svg.hashsalt": "hcsn-controller-learning-v1"})
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.5), layout="constrained")
    colors = {"direct": "#1170aa", "adam": "#d47d20"}
    for ax, (metric, title) in zip(axes.flat, metrics):
        for name, status, label in [("direct", "identified", "Replay + direct solve"),
                                    ("adam", "completed", "Adam, 32 updates")]:
            centers = []
            for x, noise in enumerate(noise_levels):
                rows = [r for r in summary[name]
                        if r["noise_std"] == noise and r["status"] == status
                        and (metric != "heldout_combined" or "heldout" in r)]
                values = [forecast_rmse(r) if metric == "heldout_combined" else r[metric]
                          for r in rows if metric == "heldout_combined" or metric in r]
                if not values:
                    centers.append(np.nan)
                    continue
                jitter = np.linspace(-0.075, 0.075, len(values)) if len(values) > 1 else [0]
                ax.scatter(x + np.asarray(jitter), values, color=colors[name], s=36, zorder=3)
                centers.append(float(np.median(values)))
            ax.plot(range(len(noise_levels)), centers, color=colors[name], alpha=.8, label=label)
        ax.set_title(title)
        ax.set_xticks(range(len(noise_levels)), ["0", "1e-8", "1e-6"])
        ax.set_xlabel("Boundary noise SD (paired amplitude panels)")
        ax.set_yscale("log")
        ax.grid(axis="y", alpha=.25)
        ax.legend()
    fig.suptitle("Known-physics boundary-supervised controller identification", fontsize=16)
    fig.supxlabel("All three Adam initial seeds shown; methods use different fitting objectives under noise.", fontsize=10)
    fig.savefig(ROOT / "controller_comparison.png", dpi=170)
    fig.savefig(ROOT / "controller_comparison.svg", metadata={"Date": None})
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.3), sharey=True, layout="constrained")
    colors = ["#1170aa", "#d47d20", "#b73b4b"]
    for ax, noise in zip(axes, noise_levels):
        for seed, color in zip(seeds, colors):
            item = next((r for r in raw["adam"]
                         if r["record"]["seed"] == seed and r["record"]["noise_std"] == noise), None)
            if item is None:
                continue
            trace = item["fit"]["trace"]
            ax.plot([t["iteration"] for t in trace], [t["loss"] for t in trace],
                    color=color, label=str(seed))
        ax.set_title(f"Boundary noise SD = {noise:g}")
        ax.set_xlabel("Full-batch Adam updates")
        ax.set_yscale("log")
        ax.grid(alpha=.25)
        ax.legend(title="Initial seed")
    axes[0].set_ylabel("Half mean squared boundary error / 0.01²")
    fig.suptitle("All fixed-budget Adam traces; no early stopping or seed selection", fontsize=14)
    fig.savefig(ROOT / "adam_traces.png", dpi=170)
    fig.savefig(ROOT / "adam_traces.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()

