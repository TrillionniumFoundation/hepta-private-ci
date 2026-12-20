"""Plot only the complete fixed v2 confirmation and its cold-verifier receipt."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ARMS = ("frozen", "sequential", "joint", "enumeration")
LABELS = ("Frozen", "Sequential", "Joint", "Enumeration")
COLORS = ("#7f8c99", "#287ab2", "#bc4b51", "#6554a4")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned_json(path, expected):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, "input identity differs")
    return json.loads(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--result-sha256", required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--verification-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = pinned_json(args.result, args.result_sha256)
    verified = pinned_json(args.verification, args.verification_sha256)
    require(
        result["schema"] == "hepta.joint-continual-result.v2"
        and result["status"] == "COMPLETED_DESCRIPTIVE"
        and result["partition"] == "confirmation"
        and result["smoke"] is False
        and result["total_cases"] == 24
        and result["seed_groups"] == 8
        and result["primary_comparison"] == "joint_minus_enumeration"
        and result["inferential_claims"] is False
        and result["rsi_claim"] is False,
        "requires the unchanged full confirmation protocol",
    )
    require(
        verified["status"] == "VERIFIED"
        and verified["cases"] == 24
        and verified["seed_groups"] == 8
        and verified["inferential_claims"] is False,
        "requires the full existing cold-verifier receipt",
    )
    denominator = result["denominators"]
    require(
        denominator["sampling_unit"] == "seed"
        and denominator["correlation_count"] == 3
        and denominator["phase_count"] == 4
        and denominator["introduced_task_counts"] == [1, 2, 3, 3]
        and denominator["family_count"] == 2
        and denominator["arm_count"] == 4,
        "unexpected aggregation denominators",
    )
    rows = sorted(result["seed_aggregates"], key=lambda row: row["seed"])
    require(
        [row["seed"] for row in rows] == list(range(2026121941, 2026121949)),
        "missing, repeated, or replaced confirmation seed",
    )
    values = np.asarray([[row["arms"][arm] for arm in ARMS] for row in rows])
    require(np.isfinite(values).all() and (values >= 0).all(), "invalid NLL")
    differences = values[:, 2] - values[:, 3]
    require(
        np.allclose(
            differences,
            [row["joint_minus_enumeration"] for row in rows],
            rtol=0,
            atol=1e-13,
        )
        and math.isclose(
            float(differences.mean()),
            result["primary_mean_delta"],
            rel_tol=0,
            abs_tol=1e-13,
        )
        and math.isclose(
            float(differences.mean()),
            verified["primary_mean_delta"],
            rel_tol=0,
            abs_tol=1e-13,
        ),
        "primary comparison disagrees with retained summaries",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
        }
    )
    fig, axes = plt.subplots(
        1, 2, figsize=(12.8, 5.6), gridspec_kw={"width_ratios": [1.05, 1]}
    )
    fig.subplots_adjust(left=0.075, right=0.98, bottom=0.21, top=0.79, wspace=0.30)
    fig.suptitle(
        "Hepta continual adaptation: frozen v2 confirmation",
        x=0.075,
        y=0.965,
        ha="left",
        fontsize=17,
        weight="bold",
    )
    fig.text(
        0.075,
        0.9,
        "8 seed groups · 24 cases · 4 trajectories · descriptive results",
        color="#526071",
        fontsize=11,
    )
    x = np.arange(4)
    jitter = np.linspace(-0.12, 0.12, len(rows))
    for index, row in enumerate(values):
        axes[0].plot(x + jitter[index], row, color="#d8dee6", linewidth=0.7, zorder=1)
    for index, color in enumerate(COLORS):
        axes[0].scatter(
            np.full(len(rows), index) + jitter,
            values[:, index],
            c=color,
            s=29,
            alpha=0.86,
            zorder=2,
        )
        mean = float(values[:, index].mean())
        axes[0].scatter(index, mean, c="#17212f", s=48, marker="D", zorder=3)
        axes[0].annotate(
            f"{mean:.5f}",
            (index, mean),
            xytext=(0, 13),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            weight="bold",
        )
    axes[0].set_xticks(x, LABELS, rotation=12)
    axes[0].set_ylabel("Confirmation NLL (lower is better)")
    axes[0].set_title("A  All seed aggregates", loc="left", weight="bold", pad=14)
    axes[0].set_ylim(0, float(values.max()) * 1.16)
    bars = ["#2d8272" if value < 0 else "#ba6b35" for value in differences]
    axes[1].bar(np.arange(8), differences, color=bars, width=0.65)
    axes[1].axhline(0, color="#253446", linewidth=0.9)
    axes[1].axhline(
        float(differences.mean()),
        color="#17212f",
        linewidth=1.2,
        linestyle="--",
        label=f"Mean {differences.mean():+.6f}",
    )
    axes[1].set_xticks(np.arange(8), [str(row["seed"])[-2:] for row in rows])
    axes[1].set_xlabel("Seed suffix (full prefix: 20261219)")
    axes[1].set_ylabel("Joint minus enumeration NLL")
    axes[1].set_title(
        "B  Prespecified primary comparison", loc="left", weight="bold", pad=14
    )
    axes[1].legend(frameon=False, fontsize=10, loc="best")
    extent = max(float(np.max(np.abs(differences))), 0.001)
    axes[1].set_ylim(
        min(0, float(differences.min())) - extent * 0.22,
        max(0, float(differences.max())) + extent * 0.22,
    )
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.17)
        ax.set_axisbelow(True)
    fig.text(
        0.075,
        0.08,
        "Dots: individual seed aggregates. Diamonds: means. Negative paired difference favors joint.",
        fontsize=10,
        color="#526071",
    )
    fig.text(
        0.075,
        0.035,
        "All fixed seeds retained; no significance, long-term dominance, product deployment, or RSI claim.",
        fontsize=10,
        color="#526071",
    )
    outputs = []
    for extension in ("png", "svg", "pdf"):
        path = args.output / ("Hepta_Continual_V2_Confirmation_20261219." + extension)
        fig.savefig(path, dpi=220, facecolor="white")
        data = path.read_bytes()
        outputs.append(
            dict(
                path=path.name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()
            )
        )
    plt.close(fig)
    receipt = dict(
        schema="hepta.joint-continual-v2-plot.v1",
        result_sha256=args.result_sha256,
        cold_verification_sha256=args.verification_sha256,
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        means={arm: float(values[:, i].mean()) for i, arm in enumerate(ARMS)},
        primary_mean_delta=float(differences.mean()),
        seed_groups=8,
        cases=24,
        inferential_claims=False,
        matplotlib=matplotlib.__version__,
        numpy=np.__version__,
        outputs=outputs,
    )
    (args.output / "MANIFEST.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
