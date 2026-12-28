"""Plot retained qualification data; no new numerical experiment is performed."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    paths = {
        "smooth": "results/smooth_risk_v1.json",
        "benchmark": "fixed_diffusion_validation/run_v1/summary.json",
        "learning": "results/learning_v1/summary.json",
    }
    data = {key: json.loads((ROOT / name).read_text()) for key, name in paths.items()}
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
        }
    )
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.4))
    blue, teal, orange = "#2364AA", "#138C80", "#D97828"
    ax = axes[0, 0]
    record = data["smooth"]["records"][0]["attempts"][-1]
    values = record["values"]
    x = [v["margin"] for v in values]
    ax.plot(
        x,
        [v["first_hit_probability"] for v in values],
        "o--",
        color=blue,
        label="First-hit probability F",
        markersize=4,
    )
    ax.plot(
        x,
        [v["value"] for v in values],
        "o-",
        color=teal,
        label="C1 stopping-risk channel P",
        markersize=4,
    )
    ax.axvline(0, color="0.55", linewidth=0.7)
    ax.set(
        xlim=(-0.03, 0.4),
        ylim=(0, 1.04),
        xlabel="Initial safety margin",
        ylabel="Channel value",
        title="A  |  Smooth contact, same first-hit model",
    )
    ax.legend(frameon=False, loc="lower left")
    ax.text(
        0.98,
        0.05,
        "Level boundary; evaluated nodes shown",
        transform=ax.transAxes,
        ha="right",
        fontsize=8,
        color="0.35",
    )
    ax = axes[0, 1]
    for row in data["smooth"]["records"]:
        a = row["attempts"][-1]
        x = [v["margin"] for v in a["contact_values"]]
        ratio = np.asarray(a["contact_ratios"]) / a["quadratic_coefficient"]
        ax.semilogx(x, ratio, "o-", markersize=3, label=row["name"].replace("_", " "))
    ax.axhline(1, color="0.25", linewidth=0.8, linestyle="--")
    ax.set(
        xlabel="Positive margin x (log scale)",
        ylabel=r"$(1-P)/(c_2 x^2)$",
        title="B  |  Quadratic contact approaches its analytic limit",
    )
    ax.legend(frameon=False, fontsize=8, ncol=2)
    ax = axes[1, 0]
    rows = data["benchmark"]["results"]
    positions = np.arange(len(rows))
    width = 0.36
    for method, offset, color in (
        ("dense", -width / 2, blue),
        ("cached", width / 2, teal),
    ):
        medians = [1000 * r["median_forward_backward_seconds"][method] for r in rows]
        ax.bar(
            positions + offset, medians, width, label=method, color=color, alpha=0.82
        )
        for j, row in enumerate(rows):
            raw = [1000 * p["wall_seconds"][method] for p in row["pairs"]]
            ax.scatter(
                j + offset + np.linspace(-0.09, 0.09, len(raw)),
                raw,
                s=9,
                c=color,
                alpha=0.6,
                edgecolors="white",
                linewidths=0.3,
            )
    ax.set_xticks(
        positions, [f"B={r['batch_size']}\nq={r['discount']:g}" for r in rows]
    )
    ax.set(
        ylabel="Forward + backward wall time (ms)",
        title="C  |  Paired kernel timings: all 7 pairs retained",
    )
    ax.legend(frameon=False, fontsize=9)
    ax = axes[1, 1]
    names = ["full_polygon", "logistic_features", "endpoint_chord", "frozen_boundary"]
    labels = ["Full polygon", "Logistic", "Endpoint chord", "Frozen"]
    colors = [teal, orange, blue, "#777777"]
    for i, name in enumerate(names):
        rmse = [
            r["models"][name]["test_risk_rmse"] for r in data["learning"]["results"]
        ]
        ax.scatter(i + np.array([-0.1, 0, 0.1]), rmse, color=colors[i], s=35)
        ax.hlines(np.mean(rmse), i - 0.2, i + 0.2, color="black", linewidth=1.5)
    ax.set_xticks(range(4), labels)
    ax.set_yscale("log")
    ax.set(
        ylabel="Held-out risk RMSE (log scale)",
        title="D  |  Observed-label learning: 3 seeds, 3-parameter full model",
    )
    ax.text(
        0.04,
        0.92,
        "Dots: seeds; bars: means (not confidence intervals)",
        transform=ax.transAxes,
        fontsize=8,
    )
    for ax in axes.flat:
        ax.grid(axis="y", alpha=0.16)
    fig.suptitle(
        "HCSN moving-boundary qualification | 18 December 2026", fontsize=16, y=0.98
    )
    fig.text(
        0.5,
        0.018,
        "Finite-horizon deterministic-boundary research. CPU timings include host noise; construction is separate.\n"
        "Small-batch cached slowdown is retained. These panels do not establish multimodal or Transformer superiority.",
        ha="center",
        fontsize=9,
        color="0.35",
    )
    fig.tight_layout(rect=(0, 0.07, 1, 0.95), h_pad=2.2, w_pad=2.3)
    for extension in ("png", "svg"):
        fig.savefig(
            args.output_dir / f"HCSN_Qualification_20261218.{extension}",
            dpi=180,
            facecolor="white",
            metadata={"Creator": "HCSN retained-data plot"},
        )
    manifest = {
        "source_sha256": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in paths.values()
        },
        "plot_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "interpretation": "Visualization of retained measurements only; no new experiment.",
    }
    (args.output_dir / "HCSN_Figure_Provenance_20261218.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
