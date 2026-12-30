"""Plot a frozen finite-trajectory observation and an algebraic capacity identity."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    raw = args.result.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "3295105838b3b830a9e1948289deb54aad292918c0618e4a5a1d654a69d70623"
    )
    result = json.loads(raw)
    observations = result["observations"]
    shifts = np.max(np.abs(observations["actual_single_anchor_head_shifts"]), axis=1)
    protected_max = observations["actual_nonzero_256_token_max_head_gap"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.9), layout="constrained")
    fig.suptitle("Protecting an anchor is weaker than protecting its continuation", fontsize=16)
    ax = axes[0]
    ax.plot(range(1, 5), shifts, color="#ba4c26", marker="o", linewidth=2.2,
            label="Actual single-anchor edit: four token positions")
    ax.axhline(protected_max, color="#167c80", linestyle="--", linewidth=1.7,
               label="Other fixture: protected edit max over 256 steps")
    ax.set_yscale("log")
    ax.set_ylim(8e-10, 0.2)
    ax.set_xticks(range(1, 5))
    ax.set_xlabel("Token position after the same initial state")
    ax.set_ylabel("Maximum absolute head-output change")
    ax.set_title("A  |  Frozen HCSN / Torch observations", loc="left", pad=14)
    ax.grid(axis="y", alpha=0.18)
    ax.legend(loc="center right", bbox_to_anchor=(1.0, 0.50), fontsize=8, frameon=False)
    ax.annotate("0.03125", (2, shifts[1]), (2.2, 0.004),
                arrowprops={"arrowstyle": "-", "color": "#ba4c26"})
    ax.text(1.15, protected_max * 2.1, f"{protected_max:.3g}", color="#167c80")
    ax = axes[1]
    ranks = np.arange(6)
    ax.plot(ranks, 5 - ranks, marker="o", color="#334d77", linewidth=2.2)
    ax.fill_between(ranks, 5-ranks, alpha=0.09, color="#334d77")
    ax.set_xticks(ranks)
    ax.set_yticks(ranks)
    ax.set_ylim(-0.2, 5.4)
    ax.set_xlabel("Rank of the protected feature space")
    ax.set_ylabel("Free dimensions per head row")
    ax.set_title("B  |  Exact linear algebra, feature dimension p = 5", loc="left", pad=14)
    ax.grid(alpha=0.16)
    ax.text(0.5, 1.4, r"$\mathrm{capacity}=p-\mathrm{rank}(F)$", fontsize=14)
    ax.annotate("Full rank permits only the zero edit", (5, 0), (1.2, 0.65),
                fontsize=9, arrowprops={"arrowstyle": "->", "color": "#334d77"})
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
    fig.supxlabel(
        "Panel A uses separate frozen fixtures and finite numerical checks. "
        "Panel B is an identity, not a measured benchmark.", fontsize=9
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=170, facecolor="white")
    plt.close(fig)
    binding = {
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "actual_single_anchor_shifts": shifts.tolist(),
        "other_fixture_actual_256_step_max": protected_max,
        "capacity_panel": "algebraic identity at p=5; no new model execution",
        "new_model_calls": 0,
        "image_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
    }
    args.output.with_suffix(".json").write_text(json.dumps(binding, indent=2) + "\n")


if __name__ == "__main__":
    main()
