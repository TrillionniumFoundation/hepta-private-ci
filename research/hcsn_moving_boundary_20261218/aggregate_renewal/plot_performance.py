"""Render preserved paired observations without rerunning the benchmark."""

import argparse
import hashlib
import json
import os
import statistics
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "hcsn-matplotlib"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RAW_SHA = "f977ebe2728af4bc6cdc24b5e72bc48fb56099994830090ef339a4be9fb56a86"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source = (
        Path(__file__).resolve().parent / "results/paired_performance_v1/summary.json"
    )
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != RAW_SHA:
        raise ValueError("the plotted summary differs from the preserved run")
    data = json.loads(raw)
    if not data["performance_claim_valid"] or not data["source_unchanged"]:
        raise ValueError("an accepted frozen panel is required")
    ns = (8, 32, 128)
    blocks = {
        b["intervals"]: b for b in data["blocks"] if b["metric"] == "forward_plus_vjp"
    }
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.4))
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.26, top=0.76, wspace=0.30)
    fig.suptitle(
        "Aggregate renewal: complete forward + gradient cost",
        x=0.08,
        y=0.96,
        ha="left",
        fontsize=17,
        weight="bold",
    )
    fig.text(
        0.08,
        0.89,
        "One shared-host CPU / FP64 run | M = 256 | 8 balanced pairs per point",
        color="#475569",
    )
    x = np.arange(3)
    for arm, color, offset, label in (
        ("old", "#64748b", -0.17, "Original cohort API"),
        ("new", "#087f8c", 0.17, "Aggregate API"),
    ):
        values = [
            statistics.median(p["duration_ns"][arm] for p in blocks[n]["pairs"]) / 1e6
            for n in ns
        ]
        bars = axes[0].bar(x + offset, values, width=0.34, color=color, label=label)
        for bar, value in zip(bars, values, strict=True):
            axes[0].annotate(
                f"{value:,.1f}",
                (bar.get_x() + bar.get_width() / 2, value),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                fontsize=9,
            )
    axes[0].set_yscale("log")
    axes[0].set_ylim(30, 4500)
    axes[0].set_ylabel("Median elapsed milliseconds (log)")
    axes[0].set_title(
        "A. Each call builds a fresh tape", loc="left", fontsize=12, weight="bold"
    )
    axes[0].legend(frameon=False, fontsize=9, loc="upper left")
    for i, n in enumerate(ns):
        pairs = blocks[n]["pairs"]
        ratios = [p["duration_ns"]["old"] / p["duration_ns"]["new"] for p in pairs]
        for first, color, offset in (
            ("old", "#64748b", -0.08),
            ("new", "#d97706", 0.08),
        ):
            values = [
                r for r, p in zip(ratios, pairs, strict=True) if p["order"][0] == first
            ]
            axes[1].scatter(
                i + offset + np.linspace(-0.02, 0.02, len(values)),
                values,
                s=35,
                color=color,
                label=first + " first" if i == 0 else None,
                zorder=3,
            )
        median = statistics.median(ratios)
        axes[1].plot(
            [i - 0.25, i + 0.25], [median, median], color="#087f8c", linewidth=2.5
        )
        axes[1].text(
            i, median + 0.08, f"{median:.3f}", ha="center", color="#087f8c", fontsize=10
        )
    axes[1].axhline(1, color="#be123c", linestyle="--", linewidth=1)
    axes[1].set_ylim(0.65, 2.5)
    axes[1].set_ylabel("Paired old / new elapsed time")
    axes[1].set_title(
        "B. Every pair and its paired median", loc="left", fontsize=12, weight="bold"
    )
    axes[1].legend(frameon=False, fontsize=9, loc="upper left")
    for ax in axes:
        ax.set_xticks(x, [str(n) for n in ns])
        ax.set_xlabel("Time intervals N")
        ax.grid(axis="y", alpha=0.15)
        ax.set_axisbelow(True)
    fig.text(
        0.08,
        0.15,
        "Negative result: N=8 forward-only paired median = 0.886 (aggregate is slower).",
        fontsize=10,
        color="#9f1239",
    )
    fig.text(
        0.08,
        0.105,
        "Different auxiliary diagnostics and state lifetimes; peak RSS was not measured. No cusp or full-network speed claim.",
        fontsize=9,
        color="#475569",
    )
    fig.text(
        0.08,
        0.065,
        "Source db0e7728cd0a | raw SHA-256 f977ebe2728a... | all 72 pairs and 36 warmups retained",
        fontsize=9,
        color="#475569",
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs = []
    for ext in ("png", "svg"):
        path = args.output_dir / f"HCSN_Aggregate_Performance_20261218.{ext}"
        if path.exists():
            raise FileExistsError(path)
        fig.savefig(path, dpi=180, facecolor="white")
        outputs.append(
            {
                "file": str(path),
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    plt.close(fig)
    print(
        json.dumps(
            {"raw_sha256": RAW_SHA, "new_benchmark_runs": 0, "outputs": outputs},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
