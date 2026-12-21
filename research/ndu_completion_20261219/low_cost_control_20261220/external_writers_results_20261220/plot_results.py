"""Render descriptive figures from completed, immutable evaluation outputs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter
import numpy as np

SEEDS = (1103, 2207, 3301)
FEE = 0.05 / 10000
FREEZE = "a61efb2c179b4ad28afcc2c5d780bd807938190fee396951d2bdbd509d6de101"
TEAL, BLUE, RED = "#087f8c", "#5677b6", "#bb4b56"
INK, MUTED, GRID = "#1e293b", "#64748b", "#dfe6ed"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def render(args):
    here = Path(__file__).resolve()
    source_hash = sha(here)
    inputs = {}

    def remember(path):
        path = Path(path)
        inputs[str(path.resolve())] = sha(path)
        return path

    def read_json(path):
        return json.loads(remember(path).read_text())

    def read_npz(path):
        with np.load(remember(path), allow_pickle=False) as arrays:
            return {key: arrays[key].copy() for key in arrays.files}

    def completed(directory, scope):
        directory = Path(directory)
        manifest = read_json(directory / "manifest.json")
        require(manifest["schema"] == "hepta.external-writers.analysis.v1"
                and manifest["scope"] == scope
                and manifest["source_freeze_sha256"] == FREEZE
                and manifest["bootstrap_performed"] is False,
                "Unexpected completed analysis")
        expected = {"summary.json", "paired_input_differences.npz", "per_input_model_mean.npz"}
        require(set(manifest["files"]) == expected, "Unexpected analysis files")
        for name, digest in manifest["files"].items():
            require(sha(directory / name) == digest, "Analysis identity changed: " + name)
        return (read_json(directory / "summary.json"),
                read_npz(directory / "paired_input_differences.npz"),
                read_npz(directory / "per_input_model_mean.npz"))

    law, paired, means = completed(args.law_analysis, "exact_320_leaf_expectation")
    sampled, _, _ = completed(args.path_analysis, "actual_single_path")
    old_dir = Path(args.legacy_scores)
    old = read_json(old_dir / "summary.json")
    old_seed_delta, new_seed_delta = [], []
    for seed in SEEDS:
        values = read_npz(old_dir / f"{seed}.npz")
        require(values["id"].shape == (360,) and len(np.unique(values["id"])) == 360,
                "Incomplete legacy cohort")
        require(old["seeds"][str(seed)]["selected"]["static"] == "static_T"
                and old["seeds"][str(seed)]["selected"]["confidence"] == "confidence_greedy",
                "Legacy policies differ")
        delta = values["confidence_greedy::utility"] - values["static_T::utility"]
        observed = float(delta.mean())
        recorded = old["seeds"][str(seed)]["paired_delta_vs_selected_static"]["confidence"]["utility"]
        require(abs(observed - recorded) <= 1e-15, "Legacy paired summary differs")
        old_seed_delta.append(observed)
        new_seed_delta.append(law["seeds"][str(seed)]["overall"]
                              ["paired_vs_static_T"]["confidence_greedy"]["utility"]["mean"])

    n = law["retained_rows"]
    require(n == 3823 and law["seed_count"] == 3 and sampled["retained_rows"] == n,
            "Unexpected external cohort")
    delta_j = paired["confidence_greedy::utility"]
    require(delta_j.shape == (n,) and np.isfinite(delta_j).all()
            and np.array_equal(paired["id"], means["id"])
            and np.array_equal(delta_j, means["confidence_greedy::utility"] - means["static_T::utility"]),
            "Unpaired ECDF input")
    aggregate = law["aggregate"]
    changes = aggregate["paired_vs_static_T"]["confidence_greedy"]
    negative, positive, zero = (int(np.sum(delta_j < 0)), int(np.sum(delta_j > 0)),
                                int(np.sum(delta_j == 0)))
    require((negative, positive, zero) ==
            tuple(changes["utility"][key] for key in ("negative", "positive", "zero")),
            "ECDF counts differ from complete analysis")
    require(abs(delta_j.mean() - changes["utility"]["mean"]) <= 1e-15,
            "ECDF mean differs")
    classes = [law["by_label_class"][str(label)] for label in range(10)]
    counts = [row["sample_count"] for row in classes]
    require(sum(counts) == n, "Class counts do not cover the cohort")
    class_j = [row["paired_vs_static_T"]["confidence_greedy"]["utility"]["mean"] for row in classes]
    class_g = [row["paired_vs_static_T"]["confidence_greedy"]["G"]["mean"] for row in classes]
    require(class_g[4] < 0, "Class 4 quality-loss annotation no longer applies")
    policies = aggregate["policies"]
    require(len(policies) == 9, "Expected all nine fixed policies")
    baseline_macs = policies["static_T"]["macs"]
    mac_reduction_pct = -100 * changes["macs"]["mean"] / baseline_macs

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10.5,
        "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": MUTED, "ytick.color": MUTED,
        "axes.edgecolor": GRID, "axes.spines.top": False,
        "axes.spines.right": False, "axes.titleweight": "bold",
        "svg.hashsalt": "hepta-external-writers-20261220",
    })
    fig, axes = plt.subplots(2, 2, figsize=(15.6, 12.5))
    fig.subplots_adjust(left=.075, right=.96, top=.805, bottom=.225,
                        hspace=.55, wspace=.28)
    fig.patch.set_facecolor("white")
    fig.text(.075, .965, "Fixed-model external validation", fontsize=24, weight="bold")
    fig.text(.075, .934,
             "0 parameter updates  |  Official UCI optdigits: 3,823 images from 30 different writers",
             fontsize=12, color=MUTED)
    fig.text(.075, .911,
             "All four panels use exact 320-leaf expectations; three frozen model seeds, unchanged validation choices.",
             fontsize=10.7, color=MUTED)
    cards = [
        (.075, "UTILITY GAIN", f"+{changes['utility']['mean']:.5f}  ΔJ"),
        (.385, "QUALITY GAIN", f"+{changes['G']['mean']:.5f}  ΔG"),
        (.695, "COMPUTE REDUCTION", f"{mac_reduction_pct:.2f}%  dense Linear MAC"),
    ]
    for x, title, value in cards:
        fig.text(x, .876, title, fontsize=9.2, weight="bold", color=MUTED)
        fig.text(x, .852, value, fontsize=15.5, weight="bold", color=TEAL)

    def decorate(ax, letter, title, subtitle):
        ax.set_facecolor("#fbfcfe")
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, lw=.7, alpha=.8)
        ax.text(0, 1.105, letter + "  " + title, transform=ax.transAxes,
                fontsize=12.2, weight="bold")
        ax.text(0, 1.033, subtitle, transform=ax.transAxes, fontsize=9.5, color=MUTED)
        ax.tick_params(length=3, width=.6)

    ax = axes[0, 0]
    decorate(ax, "A", "Utility gain by model seed", "Confidence greedy − static T; each cohort kept separate")
    x = np.arange(3)
    for offset, values, color, label in [
        (-.19, old_seed_delta, "#aebdcd", "Legacy 360 (reused development cohort)"),
        (.19, new_seed_delta, TEAL, "External 3,823 (different writers)"),
    ]:
        bars = ax.bar(x + offset, values, width=.34, color=color, label=label, zorder=3)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value + .00045,
                    f"+{value:.5f}", ha="center", va="bottom", fontsize=9.2)
    ax.set_xticks(x, [str(seed) for seed in SEEDS])
    ax.set_ylim(0, .0265)
    ax.set_xlabel("Frozen model seed")
    ax.set_ylabel(r"Mean paired utility difference $\Delta J$")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.3f}"))
    ax.legend(loc="upper right", frameon=False, fontsize=9, handlelength=1.3)

    ax = axes[0, 1]
    decorate(ax, "B", "Quality versus inference compute", "All nine policies; complete external cohort, three-seed mean")
    labels = {
        "confidence_greedy": ("Confidence", (6.75, .665), "o", TEAL),
        "state_greedy": ("State", (9.5, .668), "s", "#7259a4"),
        "blind_greedy": ("Blind", (10.1, .612), "v", "#b78523"),
        "original_greedy": ("Original", (11.9, .661), "X", "#8b6e64"),
        "static_STOP": ("Static STOP", (6.85, .522), "D", "#708298"),
        "static_T": ("Static T", (8.3, .615), "D", BLUE),
        "static_I": ("Static I", (11.6, .525), "D", "#708298"),
        "static_TI": ("Static TI", (14.55, .662), "D", "#708298"),
        "static_IT": ("Static IT", (14.55, .617), "D", "#708298"),
    }
    for name, (label, text_position, marker, color) in labels.items():
        row = policies[name]
        point = (row["macs"] / 1000, row["G"])
        ax.scatter(*point, s=74 if name == "confidence_greedy" else 48,
                   marker=marker, c=color, edgecolors="white", linewidth=.7, zorder=4)
        ax.annotate(label, xy=point, xytext=text_position, fontsize=9.4,
                    color=color, ha="center", va="center",
                    arrowprops=dict(arrowstyle="-", color=color, lw=.8,
                                    shrinkA=3, shrinkB=4))
    ax.set_xlim(5.1, 15.45)
    ax.set_ylim(.505, .682)
    ax.set_xticks([6, 8, 10, 12, 14])
    ax.set_xlabel("Expected dense Linear MAC per input (thousands)")
    ax.set_ylabel("Expected quality G")

    ax = axes[1, 0]
    decorate(ax, "C", "Class-level utility and quality", "Confidence greedy − static T; all ten digit classes")
    x = np.arange(10)
    ax.axvspan(3.54, 4.46, color="#fff0ef", zorder=0)
    ax.bar(x - .18, class_j, width=.32, color=TEAL, label=r"$\Delta J$ (utility)", zorder=3)
    ax.bar(x + .18, class_g, width=.32,
           color=[RED if value < 0 else BLUE for value in class_g],
           label=r"$\Delta G$ (quality)", zorder=3)
    ax.axhline(0, color=MUTED, lw=.9)
    ax.annotate(f"Class 4: ΔG = {class_g[4]:.5f}", xy=(4.18, class_g[4]),
                xytext=(5.2, -.0046), fontsize=9.5, color=RED,
                arrowprops=dict(arrowstyle="-", color=RED, lw=.8), va="center")
    ax.set_xticks(x, [f"{label}\nn={count}" for label, count in enumerate(counts)], fontsize=9)
    ax.set_ylim(-.0066, .033)
    ax.set_xlabel("Digit class and sample count")
    ax.set_ylabel("Mean paired difference")
    ax.legend(loc="upper left", ncol=2, frameon=False, fontsize=9.5, handlelength=1.2)

    ax = axes[1, 1]
    decorate(ax, "D", "Every external input, including losses", "ECDF of each input's paired ΔJ, averaged over three model seeds")
    ordered = np.sort(delta_j)
    cdf = np.arange(1, n + 1) / n
    lo, hi = float(ordered[0] - .015), float(ordered[-1] + .015)
    ax.axvspan(lo, 0, color="#fff0ef", zorder=0)
    ax.axvspan(0, hi, color="#eef8f7", zorder=0)
    ax.step(np.r_[lo, ordered, hi], np.r_[0., cdf, 1.], where="post",
            color=INK, linewidth=1.8, zorder=3)
    ax.axvline(0, color=MUTED, linestyle=(0, (3, 3)), linewidth=1)
    fraction = negative / n
    ax.plot([lo, 0], [fraction, fraction], color=RED, lw=.8, linestyle=(0, (2, 3)))
    ax.scatter([0], [fraction], color=RED, s=28, zorder=4)
    ax.text(.035, .91, f"{negative:,} negative ({100 * fraction:.2f}%)",
            transform=ax.transAxes, color=RED, fontsize=10, weight="bold")
    ax.text(.53, .13, f"{positive:,} positive ({100 * positive / n:.2f}%)\n{zero} exactly zero",
            transform=ax.transAxes, color=TEAL, fontsize=10, weight="bold", linespacing=1.5)
    ax.set_xlim(lo, hi)
    ax.set_ylim(0, 1.04)
    ax.set_xlabel(r"Per-input $\Delta J$  (confidence greedy − static T)")
    ax.set_ylabel("Cumulative fraction of all 3,823 inputs")
    ax.yaxis.set_major_formatter(PercentFormatter(1))

    sample_delta = sampled["aggregate"]["paired_vs_static_T"]["confidence_greedy"]
    fig.text(.075, .151, "SEPARATE SINGLE-PATH CHECK  ·  57,345 actual paths = 3,823 inputs × 3 seeds × 5 policies",
             fontsize=10.4, weight="bold", color=INK)
    fig.text(.075, .130,
             f"Sampled confidence vs static T: ΔJ = {sample_delta['utility']['mean']:+.5f}; "
             f"ΔG = {sample_delta['G']['mean']:+.5f}. These sampled values are not plotted in panels A–D.",
             fontsize=10.1, color=MUTED)
    fig.text(.075, .095,
             r"$G=\mathbf{1}_{\mathrm{correct\ text}}(1-\mathrm{weighted\ MSE})$; "
             r"$J=G-5\times10^{-6}\,\mathrm{MAC}$; dense Linear MAC only, budget 18,000 per path.",
             fontsize=9.8, color=MUTED)
    fig.text(.075, .072,
             "Descriptive fixed-model evaluation; no bootstrap or confidence intervals. Writer IDs are unavailable; "
             "input counts are not independent-writer intervals.", fontsize=9.2, color=MUTED)
    fig.text(.075, .050,
             "Source: UCI Optical Recognition of Handwritten Digits, optdigits.tra (30 writers), "
             "distinct from the legacy optdigits.tes writers. DOI: 10.24432/C50P49.",
             fontsize=9.2, color=MUTED)

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    stem = output / "fixed_model_external_validation"
    fig.savefig(stem.with_suffix(".png"), dpi=160, facecolor="white",
                pil_kwargs={"optimize": True, "compress_level": 9})
    fig.savefig(stem.with_suffix(".svg"), facecolor="white",
                metadata={"Date": None, "Description": "Fixed-model descriptive evaluation; exact laws and sampled paths separated."})
    plt.close(fig)
    require(stem.with_suffix(".png").stat().st_size < 512000, "PNG exceeds requested size bound")
    for path, digest in inputs.items():
        require(sha(path) == digest, "Input changed during plotting")
    require(sha(here) == source_hash, "Plot source changed during rendering")
    values = dict(legacy_seed_delta_J=dict(zip(map(str, SEEDS), old_seed_delta)),
                  external_seed_delta_J=dict(zip(map(str, SEEDS), new_seed_delta)),
                  aggregate_confidence_vs_static_T=changes, all_nine_policies=policies,
                  classes={str(i): dict(n=counts[i], delta_J=class_j[i], delta_G=class_g[i])
                           for i in range(10)},
                  ecdf=dict(n=n, negative=negative, positive=positive, zero=zero,
                            sorted_delta_J=ordered.tolist(), cumulative_fraction=cdf.tolist()),
                  sampled_check=sample_delta)
    data_path = output / "plot_values.json"
    data_path.write_text(json.dumps(values, indent=2, sort_keys=True, allow_nan=False) + "\n")
    provenance = dict(
        schema="hepta.external-writers.figure-provenance.v1",
        created_utc=datetime.now(timezone.utc).isoformat(),
        source_file=here.name, source_sha256=source_hash, inputs_sha256=inputs,
        source_freeze_sha256=FREEZE, numpy_version=np.__version__, matplotlib_version=matplotlib.__version__,
        panels_scope="exact_320_leaf_expectation", sampled_paths_displayed_only_as_separate_footer=57345,
        parameter_updates=0, bootstrap_performed=False, uncertainty_intervals_drawn=False,
        source_data_modified=False, fee_per_dense_linear_mac=FEE, budget=18000,
        source_url="https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits",
        artifacts={path.name: dict(sha256=sha(path), bytes=path.stat().st_size)
                   for path in (stem.with_suffix(".png"), stem.with_suffix(".svg"), data_path)})
    (here.parent / "PLOT_PROVENANCE.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(provenance, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("law-analysis", "path-analysis", "legacy-scores", "output"):
        parser.add_argument("--" + name, required=True)
    render(parser.parse_args())
