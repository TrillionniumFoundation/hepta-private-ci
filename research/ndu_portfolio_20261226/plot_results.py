"""Render frozen finite-law results without rerunning or tuning experiments."""

import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
SCHEDULES = ("uniform", "adaptive_widest", "fair_two_then_widest")
LABELS = ("Uniform", "Widest interval", "Fair allocation")
COLORS = ("#65758b", "#b6653b", "#178379")


def main():
    holdout_path = ROOT / "theory_holdout_results.json"
    original_path = ROOT / "theory_anytime_results.json"
    holdout = json.loads(holdout_path.read_text())
    original = json.loads(original_path.read_text())
    rows = {(r["case"], r["schedule"]): r for r in holdout["summary"]}
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "axes.titlesize": 12,
        "svg.hashsalt": "ndu-portfolio-20261226", "savefig.facecolor": "white",
    })
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 9.1))
    fig.subplots_adjust(left=0.085, right=0.965, top=0.86, bottom=0.12,
                        wspace=0.30, hspace=0.53)
    fig.suptitle("NDU action estimation: efficiency and its limits", x=0.085,
                 y=0.97, ha="left", fontsize=21, weight="bold", color="#223047")
    fig.text(0.085, 0.923, "Frozen finite joint laws · 128 fresh seeds per case · 2,048-sample cap",
             fontsize=12, color="#526176")

    ax = axes[0, 0]
    means = [rows["separated", s]["mean_samples"] for s in SCHEDULES]
    bars = ax.bar(LABELS, means, color=COLORS, width=0.58)
    ax.bar_label(bars, fmt="%.2f", padding=5, fontsize=11)
    ax.set_ylim(0, 740)
    ax.set_ylabel("Mean observations until ordering resolves")
    ax.set_title("A  Easy case: all 128 runs resolve", loc="left", pad=14)
    ax.text(0.02, 0.95, "Fair − uniform: −16.30 observations (−2.66%)",
            transform=ax.transAxes, color=COLORS[2], fontsize=10)
    ax.yaxis.grid(alpha=0.15)
    ax.set_axisbelow(True)

    ax = axes[0, 1]
    bottom = np.zeros(3)
    modality_colors = ("#334e68", "#378d98", "#b4cba5", "#d9ae71")
    for modality, color in zip(("text", "audio", "image", "video"), modality_colors):
        counts = np.array([rows["rare_tail", s]["mean_counts"][modality] for s in SCHEDULES])
        ax.bar(LABELS, counts, bottom=bottom, color=color, label=modality, width=0.58)
        bottom += counts
    ax.set_ylabel("Mean observations by action")
    ax.set_ylim(0, 2350)
    ax.set_title("B  Rare tail: allocation prevents starvation", loc="left", pad=14)
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.01),
              frameon=False, fontsize=8.5, columnspacing=1.0)
    ax.text(0.01, -0.24, "Mean regret: 0 / 0.19875 / 0; all three remain unresolved.",
            transform=ax.transAxes, fontsize=9.5, color="#526176")

    ax = axes[1, 0]
    modes = ("anytime", "fixed_n_reused_scope_025", "fixed_n_reused_family_05")
    mode_labels = ("Anytime", "Repeated fixed 2.5%", "Repeated fixed 5%")
    probabilities = {(r["bernoulli_p"], r["mode"]): r["failure_probability"]
                     for r in original["exhaustive_prefix_probabilities"]}
    positions = np.arange(3)
    for i, (mode, label, color) in enumerate(zip(modes, mode_labels,
                                                (COLORS[2], COLORS[0], COLORS[1]))):
        values = [probabilities[p, mode] for p in ("1/2", "1/10", "1/100")]
        ax.bar(positions + (i - 1) * 0.25, values, width=0.23, color=color, label=label)
    ax.axhline(0.025, ls="--", lw=1, color="#64748b", label="First-round 2.5% budget")
    ax.set_yscale("log")
    ax.set_ylim(1e-9, 0.35)
    ax.set_xticks(positions, ("p = 1/2", "p = 1/10", "p = 1/100"))
    ax.set_ylabel("Probability of any crossing in 512 looks")
    ax.set_title("C  Repeated fixed-sample intervals can fail", loc="left", pad=14)
    ax.legend(loc="upper right", frameon=True, framealpha=0.95, fontsize=8.5)

    ax = axes[1, 1]
    samples = np.arange(0, 5001)
    no_tail = np.exp(samples * np.log1p(-0.001))
    ax.plot(samples, no_tail / (1.0 + no_tail), color=COLORS[2], lw=2.5)
    ax.axhline(0.05, ls="--", color="#64748b", lw=1)
    ax.axvline(2048, ls=":", color=COLORS[1], lw=1.5)
    q = 0.999 ** 2048
    ax.scatter([2048], [q / (1 + q)], color=COLORS[1], zorder=3)
    ax.annotate("2,048 → at least 11.42%", (2048, q / (1 + q)),
                xytext=(2200, 0.22), arrowprops={"arrowstyle": "-", "color": COLORS[1]},
                fontsize=10, color=COLORS[1])
    ax.set_xlim(0, 5000)
    ax.set_ylim(0, 0.53)
    ax.set_ylabel("Lower bound on worst-world error")
    ax.set_xlabel("Pathwise cap on the unknown action's observations")
    ax.set_title("D  Rare-tail information limit", loc="left", pad=14)
    ax.text(0.98, 0.88, "Two admissible laws; tail probability 0.001",
            ha="right", transform=ax.transAxes, fontsize=9, color="#526176")
    fig.text(0.085, 0.038,
             "A–B: preregistered seed holdout. C: integer-weight prefix enumeration with 80-digit thresholds.\n"
             "D: scoped two-world lower bound, not a model benchmark. These results do not establish natural-media generation quality.",
             color="#526176", fontsize=9.4, linespacing=1.5)
    for suffix in ("png", "svg"):
        fig.savefig(ROOT / f"ndu_portfolio_results.{suffix}", dpi=180,
                    metadata={"Date": None} if suffix == "svg" else {})
    plt.close(fig)
    manifest = {
        "inputs": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (holdout_path, original_path)},
        "renderer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "outputs": {f"ndu_portfolio_results.{suffix}": hashlib.sha256(
            (ROOT / f"ndu_portfolio_results.{suffix}").read_bytes()).hexdigest()
                    for suffix in ("png", "svg")},
        "matplotlib": matplotlib.__version__, "numpy": np.__version__,
        "scope": "Exact values from frozen result files; no experiment rerun or tuning.",
    }
    (ROOT / "figure_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
