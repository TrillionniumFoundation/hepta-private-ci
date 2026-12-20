"""Plot the frozen v1 seed aggregates; no fitting or inferential statistics."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.result.read_bytes()
    result = json.loads(raw)
    rows = result["seed_aggregates"]
    if (
        result["partition"] != "confirmation"
        or result["smoke"]
        or result["inferential_claims"]
        or result["seed_groups"] != 8
        or [r["seed"] for r in rows] != list(range(2026121921, 2026121929))
    ):
        raise ValueError("figure requires the original full v1 confirmation result")
    arms = {a: np.array([r["arms"][a] for r in rows]) for a in rows[0]["arms"]}
    delta = arms["joint"] - arms["sequential"]
    if not np.isfinite(np.concatenate([*arms.values(), delta])).all():
        raise ValueError("nonfinite source value")
    if not np.allclose(
        delta, [r["joint_minus_sequential"] for r in rows], rtol=0, atol=1e-14
    ) or not np.isclose(delta.mean(), result["primary_mean_delta"], rtol=0, atol=1e-14):
        raise ValueError("source contrast identity differs")
    args.output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
            "svg.hashsalt": "hepta-joint-v1-frozen",
            "pdf.fonttype": 42,
        }
    )
    fig, axes = plt.subplots(
        1, 2, figsize=(12.4, 6.7), gridspec_kw={"width_ratios": [1.25, 1]}
    )
    fig.subplots_adjust(left=0.12, right=0.94, top=0.77, bottom=0.26, wspace=0.38)
    y = np.arange(len(rows))
    left, right = axes
    left.hlines(
        y,
        np.minimum(arms["joint"], arms["sequential"]),
        np.maximum(arms["joint"], arms["sequential"]),
        color="#b4bac3",
        lw=2,
        zorder=1,
    )
    for arm, label, color, marker in (
        ("frozen", "Frozen", "#949da9", "o"),
        ("sequential", "Sequential", "#2464a5", "s"),
        ("joint", "Joint", "#b54b32", "D"),
    ):
        left.scatter(
            arms[arm], y, label=label, color=color, marker=marker, s=42, zorder=3
        )
    left.set_yticks(y, [str(r["seed"]) for r in rows])
    left.invert_yaxis()
    left.set_xlabel("Mean confirmation NLL (lower is better)")
    left.set_ylabel("Independent seed")
    left.set_title("A  Paired seed outcomes", loc="left", fontweight="bold", pad=16)
    left.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, frameon=False)
    left.grid(axis="x", color="#e7eaee")
    right.barh(
        y,
        delta,
        color=np.where(delta <= 0, "#247f72", "#c26a3a"),
        height=0.62,
        zorder=2,
    )
    right.axvline(0, color="#333b46", lw=1.1)
    right.axvline(
        delta.mean(),
        color="#536173",
        lw=1.2,
        linestyle="--",
        label=f"Mean {delta.mean():+.4f}",
    )
    for row_y, value in zip(y, delta):
        right.annotate(
            f"{value:+.4f}",
            (value, row_y),
            xytext=(5 if value >= 0 else -5, 0),
            textcoords="offset points",
            ha="left" if value >= 0 else "right",
            va="center",
            fontsize=9,
        )
    right.set_xlim(-0.06, 0.13)
    right.set_xticks([-0.04, 0.00, 0.04, 0.08, 0.12])
    right.set_yticks(y, [str(r["seed"])[-2:] for r in rows])
    right.invert_yaxis()
    right.set_xlabel("NLL difference: joint minus sequential")
    right.set_title("B  Primary paired contrast", loc="left", fontweight="bold", pad=16)
    right.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), frameon=False)
    right.grid(axis="x", color="#e7eaee")
    fig.text(
        0.12,
        0.93,
        "Joint adoption did not outperform the strong sequential baseline",
        fontsize=16,
        fontweight="bold",
        color="#1d2b3e",
    )
    fig.text(
        0.12,
        0.875,
        f"Mean NLL: sequential {arms['sequential'].mean():.4f}  |  joint {arms['joint'].mean():.4f}  |  joint worse in {int((delta > 0).sum())}/8 seeds",
        fontsize=11,
        color="#475569",
    )
    fig.text(
        0.12,
        0.045,
        "Frozen v1 protocol; 8 seed groups, 24 cases. Within-seed correlations, phases and families are aggregated.\nDescriptive outcomes only. No significance, native deployment, or RSI claim.",
        fontsize=9,
        color="#596579",
        linespacing=1.6,
    )
    artifacts = []
    stem = "Hepta_Joint_Continual_V1_20261219"
    for extension in ("png", "svg", "pdf"):
        path = args.output / (stem + "." + extension)
        metadata = (
            {"Date": None}
            if extension == "svg"
            else {"CreationDate": None, "ModDate": None}
            if extension == "pdf"
            else None
        )
        fig.savefig(path, dpi=180, facecolor="white", metadata=metadata)
        artifacts.append(
            dict(
                name=path.name,
                bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            )
        )
    plt.close(fig)
    manifest = dict(
        source_sha256=hashlib.sha256(raw).hexdigest(),
        plot_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        matplotlib=matplotlib.__version__,
        numpy=np.__version__,
        seed_count=len(rows),
        mean_nll={a: float(v.mean()) for a, v in arms.items()},
        primary_mean_delta=float(delta.mean()),
        inferential_claims=False,
        artifacts=artifacts,
    )
    (args.output / (stem + "_Manifest.json")).write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    )
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
