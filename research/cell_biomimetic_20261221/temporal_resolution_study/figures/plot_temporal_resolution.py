"""Render fixed published CSV rows; no fitting, simulation, or native execution."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, LogLocator, NullLocator


BASE = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
PINS = {
    "SOURCE_FREEZE.json": "4cbde7cf4b18ec09c4a352518dedcc9882b70024064ed63cabaf7d06d14887e5",
    "PROTOCOL.json": "7e994ced8124cf606f3c62df5464583ea50a7bafead938de5c5e4013dc40efc2",
    "analyze.py": "170326cfea6d0df233b9e38a01651a74f28aff678a0b24e5d8008ebbe53955e8",
    "evidence_v1/ARTIFACT_MANIFEST.json": "c16d23bc6c952f006ba07b9a4a5a57f1302402bc335d818d1fb6ecdee445c83d",
    "evidence_v1/aggregate_metrics.csv": "188cfc15917320e2f02a7026fa6aa7e15fd774838664243086c0de9c214b2b22",
    "evidence_v1/per_seed_metrics.csv": "d2e8b975b341c46c5307014d767dae8b6892eac00e0fb160271913ce7259de40",
}
KEYS = ("horizon", "grid", "arm", "precision", "target")
SEEDS = {str(2026122101 + i) for i in range(8)}
PRECISION = "float64_reference"
ARMS = (
    ("rot_be", "Rotational BE", "#246A99", "o"),
    ("diag_q_rot_input", r"Matched q, same $G_R$", "#C47C29", "s"),
    ("diag8_shared_input", "8 scalar decays", "#288777", "^"),
    ("history8", "Latest 8 events", "#526171", "P"),
    ("history7_first", "Latest 7 + first event", "#8A5A9B", "D"),
)
STEM = "temporal_generalization_and_first_cue"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_pins() -> None:
    for relative, expected in PINS.items():
        require(digest(BASE / relative) == expected, f"Frozen input changed: {relative}")


def read_csv(relative: str) -> list[dict[str, str]]:
    with (BASE / relative).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_and_verify() -> dict[tuple[str, ...], dict[str, str]]:
    """Validate every aggregate against its eight retained seed rows."""
    verify_pins()
    aggregate = read_csv("evidence_v1/aggregate_metrics.csv")
    per_seed = read_csv("evidence_v1/per_seed_metrics.csv")
    require(len(aggregate) == 864 and len(per_seed) == 6912, "Unexpected frozen row count")
    indexed = {tuple(row[k] for k in KEYS): row for row in aggregate}
    require(len(indexed) == len(aggregate), "Duplicate aggregate key")
    grouped: dict[tuple[str, ...], dict[str, float]] = {}
    for row in per_seed:
        key = tuple(row[k] for k in KEYS)
        group = grouped.setdefault(key, {})
        require(row["seed"] not in group, "Duplicate seed in a profile")
        value = float(row["nmse"])
        require(math.isfinite(value) and value >= 0, "Invalid retained NMSE")
        group[row["seed"]] = value
    require(set(indexed) == set(grouped), "Aggregate / per-seed profile mismatch")
    for key, row in indexed.items():
        group = grouped[key]
        require(set(group) == SEEDS and row["seeds"] == "8", "Unexpected seed membership")
        values = list(group.values())
        expected = {
            "nmse_mean": statistics.fmean(values),
            "nmse_seed_sd": statistics.stdev(values),
            "nmse_min": min(values),
            "nmse_max": max(values),
        }
        for field, value in expected.items():
            require(math.isclose(float(row[field]), value, rel_tol=2e-13, abs_tol=1e-15),
                    f"Aggregate {field} disagrees with retained seeds: {key}")
    return indexed


def select(indexed: dict, horizon: int, grid: str, arm: str, target: str) -> dict:
    return indexed[(str(horizon), grid, arm, PRECISION, target)]


def point(row: dict) -> tuple[float, float]:
    mean, sd = float(row["nmse_mean"]), float(row["nmse_seed_sd"])
    require(mean - sd > 0, "Log-scale error bar would require undisclosed clipping")
    return mean, sd


def draw(indexed: dict) -> tuple[list[dict], list[Path]]:
    matplotlib.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.labelsize": 10.5, "axes.titlesize": 12, "axes.titleweight": "semibold",
        "axes.edgecolor": "#AAB2BB", "axes.linewidth": 0.7,
        "xtick.color": "#35404D", "ytick.color": "#35404D",
        "text.color": "#25313F", "axes.labelcolor": "#35404D",
        "svg.fonttype": "none", "svg.hashsalt": "hepta-temporal-resolution-frozen-v1",
        "savefig.facecolor": "white", "figure.facecolor": "white",
    })
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.3), gridspec_kw={"wspace": 0.29})
    fig.subplots_adjust(left=0.073, right=0.978, top=0.79, bottom=0.30)
    fig.suptitle("Temporal generalization and first-event retention", x=0.073, ha="left",
                 y=0.972, fontsize=18, fontweight="semibold")
    fig.text(0.073, 0.913, "Frozen readouts  ·  8 fixed seeds  ·  8-dimensional states  ·  Host float64 reference",
             fontsize=10.4, color="#526171")
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#DCE2E8", linewidth=0.7, zorder=0)
        ax.tick_params(axis="both", labelsize=9.5, length=3.5)
        ax.set_axisbelow(True)

    plotted = []
    left, right = axes
    left.set_title("A   Oscillation across evaluation grids", loc="left", pad=27)
    left.text(0, 1.035, "Test duration T = 32; coarse-grid training at T = 4", transform=left.transAxes,
              fontsize=9.3, color="#526171")
    grids = ("coarse", "fine", "irregular")
    for index, (arm, label, color, marker) in enumerate(ARMS[:4]):
        rows = [select(indexed, 32, grid, arm, "exact_oscillator") for grid in grids]
        values = [point(row) for row in rows]
        x = [i + (index - 1.5) * 0.13 for i in range(3)]
        left.errorbar(x, [v[0] for v in values], yerr=[v[1] for v in values],
                      fmt=marker, markersize=6.1, color=color, markeredgewidth=0.8,
                      capsize=3, capthick=1, elinewidth=1.25, zorder=3)
        plotted.extend({"panel": "A", **row} for row in rows)
    left.set(xlim=(-0.42, 2.42), ylim=(-0.013, 0.49), xlabel="Evaluation grid",
             ylabel="Normalized mean-squared error (NMSE)")
    left.set_xticks(range(3), ["Coarse", "Fine", "Irregular"])
    left.set_yticks([0, 0.1, 0.2, 0.3, 0.4])

    right.set_title("B   First cue over increasing duration", loc="left", pad=27)
    right.text(0, 1.035, "Coarse grid; explicit first-event memory included", transform=right.transAxes,
               fontsize=9.3, color="#526171")
    durations = (4, 8, 16, 32)
    for arm, label, color, marker in ARMS:
        rows = [select(indexed, horizon, "coarse", arm, "first_cue") for horizon in durations]
        values = [point(row) for row in rows]
        persistent = arm == "history7_first"
        right.errorbar(durations, [v[0] for v in values], yerr=[v[1] for v in values],
                       color=color, marker=marker, markersize=7 if persistent else 5.4,
                       markerfacecolor="none" if persistent else color,
                       markeredgewidth=1.15 if persistent else 0.8,
                       linewidth=1.5, capsize=2.7, capthick=0.9, elinewidth=1.1, zorder=4)
        plotted.extend({"panel": "B", **row} for row in rows)
    right.set_xscale("log", base=2)
    right.set_yscale("log", base=10)
    right.set(xlim=(3.55, 36), ylim=(5e-9, 65), xlabel="Test duration T (log₂ spacing)",
              ylabel="NMSE (log scale)")
    right.xaxis.set_major_locator(FixedLocator(durations))
    right.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{int(value)}"))
    right.xaxis.set_minor_locator(NullLocator())
    right.yaxis.set_major_locator(LogLocator(base=10, numticks=7))
    right.yaxis.set_minor_locator(NullLocator())
    right.axhline(1, color="#7F8A97", linewidth=0.85, linestyle=(0, (4, 3)), zorder=1)
    right.text(34, 0.31, "Zero-prediction reference: NMSE = 1", fontsize=8.1, color="#627080", ha="right")
    first = float(select(indexed, 4, "coarse", "history7_first", "first_cue")["nmse_mean"])
    right.annotate("Both history baselines coincide\nat the training duration",
                   xy=(4, first), xytext=(9, 5e-5), fontsize=8.0, color="#687480",
                   arrowprops={"arrowstyle": "-", "color": "#A1AAB5", "lw": 0.75},
                   va="center", ha="left")

    handles = [Line2D([0], [0], color=color, marker=marker, linewidth=1.4,
                      markerfacecolor="none" if arm == "history7_first" else color,
                      markersize=6, label=label) for arm, label, color, marker in ARMS]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.53, 0.125),
               ncol=3, frameon=False, columnspacing=2.0, handletextpad=0.7,
               labelspacing=0.85, fontsize=9.5)
    fig.text(0.073, 0.105,
             "Points and bars: arithmetic mean ± 1 sample SD across 8 seeds; lower is better. "
             "Readouts fitted once at T = 4 on the coarse grid.", fontsize=8.6, color="#526171")
    fig.text(0.073, 0.074,
             "Right: logarithmic display of the original NMSE means and SDs; no averaging in log space, "
             "clipping, confidence intervals, or significance claim.", fontsize=8.4, color="#526171")
    fig.text(0.073, 0.034,
             "Frozen CSV SHA256: aggregate 188cfc15917320e2…  |  per-seed d2e8b975b341c46c…  "
             "Full pins and selected rows accompany this figure.", fontsize=7.7, color="#788391")

    output = [OUT / f"{STEM}.svg", OUT / f"{STEM}.png"]
    fig.savefig(output[0], metadata={"Date": None, "Creator": "Matplotlib; fixed CSV visualization"})
    fig.savefig(output[1], dpi=300, metadata={"Software": "Matplotlib", "Description": "Frozen host float64 metrics; mean ± seed SD"})
    plt.close(fig)
    return plotted, output


def main() -> None:
    indexed = load_and_verify()
    plotted, output = draw(indexed)
    table = OUT / "PLOTTED_POINTS.csv"
    with table.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["panel", *next(iter(indexed.values())).keys()])
        writer.writeheader()
        writer.writerows(plotted)
    verify_pins()
    provenance = {
        "schema": "hepta.temporal-resolution.figure.v1",
        "source_sha256": PINS,
        "plot_script_sha256": digest(Path(__file__).resolve()),
        "software": {"python": platform.python_version(), "matplotlib": matplotlib.__version__},
        "data_mode": PRECISION,
        "selection": "Requested post-run illustration; selected arms were present in the frozen protocol.",
        "arm_labels": {arm: label for arm, label, _, _ in ARMS},
        "panel_A": {"target": "exact_oscillator", "horizon": 32,
                    "grids": ["coarse", "fine", "irregular"], "arms": [arm[0] for arm in ARMS[:4]]},
        "panel_B": {"target": "first_cue", "grid": "coarse", "horizons": [4, 8, 16, 32],
                    "arms": [arm[0] for arm in ARMS], "y_display": "log10", "x_display": "log2"},
        "statistics": {"mean": "Arithmetic mean of retained per-seed NMSE values",
                       "error_bars": "Sample standard deviation across the same 8 fixed seeds; ddof = 1",
                       "nmse_recomputed": False, "aggregate_rechecked_against_all_6912_seed_rows": True,
                       "validated_aggregate_profiles": len(indexed), "selected_points": len(plotted),
                       "log_transform_before_averaging": False, "error_bar_clipping": False,
                       "confidence_interval_or_significance_claim": False},
        "scope": {"new_training": False, "new_trials": False, "native_calls": 0,
                  "frozen_inputs_unchanged_after_render": True},
        "output_sha256": {path.name: digest(path) for path in [*output, table]},
    }
    (OUT / "FIGURE_PROVENANCE.json").write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"validated_profiles": len(indexed), "plotted_points": len(plotted),
                      "files": [str(path) for path in output], "frozen_inputs_unchanged": True}))


if __name__ == "__main__":
    main()
