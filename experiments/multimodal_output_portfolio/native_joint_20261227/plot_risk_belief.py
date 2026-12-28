"""Render the exact finite counterexample from the executed result artifact."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    result_path = args.directory / "risk_belief_results.json"
    raw = result_path.read_bytes()
    result = json.loads(raw)
    values = result["counterexample"]
    p = [float(Fraction(v)) for v in values["ordinary_posterior_after_either_tag"]]
    risk = [[float(Fraction(v)) for v in row] for row in values["risk_beliefs"]]
    ces = [values["posterior_only_root_ce"], values["optimum_root_ce"]]

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#9aa7b0", "axes.labelcolor": "#243747",
        "text.color": "#243747", "xtick.color": "#243747",
        "ytick.color": "#243747", "svg.hashsalt": "hepta-risk-belief-v2",
    })
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    fig.patch.set_facecolor("#fcfcfa")
    for ax in axes:
        ax.set_facecolor("#fcfcfa")
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dce2e4", linewidth=0.7)
    x = np.arange(3)
    low_state = [p[0], risk[0][0], risk[1][0]]
    high_state = [p[1], risk[0][1], risk[1][1]]
    axes[0].bar(x, low_state, width=0.58, color="#227c9d", label="Hidden state 0")
    axes[0].bar(x, high_state, bottom=low_state, width=0.58,
                color="#e9b44c", label="Hidden state 1")
    for j, (a, b) in enumerate(zip(low_state, high_state)):
        axes[0].text(j, a / 2, f"{a:.1f}", ha="center", va="center", color="white",
                     fontweight="bold")
        axes[0].text(j, a + b / 2, f"{b:.1f}", ha="center", va="center",
                     color="#243747", fontweight="bold")
    axes[0].set_xticks(x, ["Ordinary posterior\n(either tag)",
                          "Risk belief\n(tag 0)", "Risk belief\n(tag 1)"])
    axes[0].set_ylim(0, 1.14)
    axes[0].set_yticks([0, 0.25, 0.5, 0.75, 1])
    axes[0].set_ylabel("Normalized information-state mass")
    axes[0].set_title("Same posterior, different control information", loc="left", pad=16,
                       fontsize=12, fontweight="bold")
    axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, 1.005),
                   ncol=2, frameon=False, fontsize=9)

    bars = axes[1].bar([0, 1], ces, width=0.5, color=["#9aa7b0", "#227c9d"])
    moments = [values["posterior_only_best_root_moment_exact"],
               values["optimum_root_moment_exact"]]
    for bar, ce, moment in zip(bars, ces, moments):
        axes[1].text(bar.get_x() + bar.get_width() / 2, ce + 0.035,
                     f"{ce:.6f}\nMoment = {moment}", ha="center", va="bottom", fontsize=10)
    axes[1].set_xticks([0, 1], ["Best posterior-only\npolicy", "Risk-belief / full-history\noptimal policy"])
    axes[1].set_ylabel("Root certainty equivalent (reward units)")
    axes[1].set_ylim(0, 1.82)
    axes[1].set_yticks([0, 0.4, 0.8, 1.2, 1.6])
    axes[1].set_title("Preserved history improves the global objective", loc="left", pad=16,
                       fontsize=12, fontweight="bold")
    axes[1].text(0.5, 1.69, f"Exact gap = log₂(5/4) = {values['root_ce_gap']:.6f}",
                 ha="center", va="center", fontsize=11, fontweight="bold", color="#227c9d")
    fig.subplots_adjust(left=0.075, right=0.985, bottom=0.24, top=0.85, wspace=0.3)
    fig.text(0.075, 0.04,
             "Finite two-state counterexample; identical observations, generator and budget. "
             "Risk sensitivity η = ln 2.\n"
             "Exact rational policy evaluation; this figure measures information loss, not natural-media generation quality.",
             fontsize=9, color="#526574", linespacing=1.6)
    artifacts = {}
    for extension in ["png", "svg"]:
        path = args.directory / f"risk_belief_control.{extension}"
        fig.savefig(path, dpi=180, facecolor=fig.get_facecolor(),
                    metadata={"Date": None} if extension == "svg" else {})
        artifacts[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    plt.close(fig)
    manifest = {
        "schema": "hepta.ndu.risk-belief-figure.v2",
        "source_result": result_path.name,
        "source_result_sha256": hashlib.sha256(raw).hexdigest(),
        "experiment_source_sha256": result["source_sha256"],
        "plot_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "Exact finite counterexample only; no model-quality or performance claim.",
        "artifacts": artifacts,
    }
    (args.directory / "figure_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
