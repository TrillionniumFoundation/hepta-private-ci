"""Plot recorded qualification data without recomputing or fitting results."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    data = json.loads((root / "results.json").read_text())
    errors = [row["all_parameters"]["relative_l2"] for row in data["parameter_differences"]]
    errors.append(data["frozen_boundary_negative"]["gradient_error"]["relative_l2"])
    history = data["optimization"]
    losses = [history["initial_loss"]] + [step["after"] for step in history["history"]]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    axes[0].bar(["Full: h=2e-4", "Full: h=5e-5", "Frozen boundary"], errors,
                color=["#2864a0", "#4c92c3", "#be5735"])
    axes[0].set(yscale="log", ylabel="Relative L2 gradient error", title="16 financial coordinates vs central differences")
    axes[0].tick_params(axis="x", labelsize=8)
    axes[1].plot(range(len(losses)), losses, "o-", color="#2864a0")
    axes[1].set(xlabel="Accepted optimization steps", ylabel="Synthetic last-layer trajectory loss",
                title="Bounded optimization on the same ODE")
    axes[1].ticklabel_format(axis="y", style="sci", scilimits=(0, 0))
    for ax in axes:
        ax.grid(axis="y", alpha=.2)
    fig.savefig(root / "gradient_and_loss.svg")
    if args.preview:
        fig.savefig(args.preview, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
