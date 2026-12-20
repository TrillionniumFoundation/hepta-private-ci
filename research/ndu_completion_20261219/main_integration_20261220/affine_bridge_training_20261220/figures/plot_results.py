"""Render frozen affine results; never train, generate, score, or read labels.

Only SUMMARY.json, TRAINING.json and UPDATES.jsonl are data inputs. All three
byte identities are pinned below. Reproduction may use any directory containing
the identical run_once/ and scores_once/ artifacts. Rendering metadata is not an
additional scientific experiment or an independent statistical replication.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator, StrMethodFormatter
import numpy as np


INPUTS = {
    "scores_once/SUMMARY.json": {
        "bytes": 326182,
        "sha256": "961c53e1b746520bfdad03d7a2f2de324639e31ff9fd99bc10ce84e8f3c2a8e8",
    },
    "run_once/TRAINING.json": {
        "bytes": 1926,
        "sha256": "838c2f4c5bdbec72308544599eea53f408f25a4a3d54e0392c5d4f948647fdc2",
    },
    "run_once/UPDATES.jsonl": {
        "bytes": 44314,
        "sha256": "35237c4873c1653fb4357d1ad92665379e48f460784803948b173d060768d68b",
    },
}
ARMS = ["initial", "conditional_nll", "ndu", "affine_expected_return"]
LABELS = ["Initial\n(frozen)", "NLL\n(frozen)", "Entropic\n(frozen)", "Affine\n(new)"]
COLORS = ["#6B7280", "#0072B2", "#009E73", "#D55E00"]
OUTPUT_NAMES = [
    "affine_results.png", "affine_results.svg", "FIGURE_DATA.json", "PLOT_METADATA.json"
]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def read_inputs(root):
    raw = {}
    for relative, expected in INPUTS.items():
        data = (root / relative).read_bytes()
        need(identity(data) == expected, "frozen data identity mismatch: " + relative)
        raw[relative] = data
    return (
        json.loads(raw["scores_once/SUMMARY.json"]),
        json.loads(raw["run_once/TRAINING.json"]),
        [json.loads(line) for line in raw["run_once/UPDATES.jsonl"].splitlines() if line],
    )


def select_one(rows, **criteria):
    found = [row for row in rows if all(row.get(key) == value for key, value in criteria.items())]
    need(len(found) == 1, "non-unique frozen summary selection: " + repr(criteria))
    return found[0]


def extract(summary, training, updates):
    need(summary["schema"] == "hepta.ndu.affine-bridge-scores.v1" and summary["passed"] is True,
         "unexpected or unsuccessful frozen scoring receipt")
    need(summary["training"] == training, "scoring/training receipt mismatch")
    need(training["arm"] == "affine_expected_return" and training["steps"] == 100,
         "unexpected training arm or update count")
    need([row["step"] for row in updates] == list(range(1, 101)), "update coverage mismatch")
    need(updates[0]["pre_update_loss"] == training["initial_loss"], "initial value binding")
    need(updates[-1]["post_update_array"] == training["final_array"], "final parameter binding")
    primary = summary["primary"]
    need(primary["split"] == "sealed_test" and primary["reused_development_cohort"] is True
         and primary["fresh_prospective_test"] is False, "development-data scope changed")
    need(summary["limitations"]["new_training_arms"] == 1
         and summary["limitations"]["three_seeds_are_independent_training_repeats"] is False,
         "training/sampling scope changed")
    exact, actual = [], []
    for arm in ARMS:
        row = select_one(summary["exact_groups"], arm=arm, split=primary["split"], participant_id="all")
        need(row["contexts"] == 32, "exact context count changed")
        exact.append({
            "arm": arm, "contexts": row["contexts"],
            "expected_missing_accuracy": row["mean_expected_missing_accuracy"],
            "expected_affine_return": row["mean_expected_affine_return"],
            "fixed_character_fee": row["mean_fixed_character_fee"],
        })
        for mode, draws in [("bridge", 96), ("map", 32)]:
            row = select_one(summary["actual_groups"], arm=arm, split=primary["split"],
                             participant_id="all", base_seed="all_draws", mode=mode)
            need(row["contexts"] == 32 and row["output_draws"] == draws, "actual output count changed")
            need(float(Fraction(row["mean_missing_accuracy_fraction"])) == row["mean_missing_accuracy"],
                 "fraction/binary64 accuracy mismatch")
            actual.append({
                "arm": arm, "mode": mode, "contexts": row["contexts"], "output_draws": draws,
                "mean_missing_accuracy": row["mean_missing_accuracy"],
                "mean_missing_accuracy_fraction": row["mean_missing_accuracy_fraction"],
                "constraint_valid_count": row["constraint_valid_count"],
            })
    trace = [{
        "completed_updates": row["step"] - 1,
        "expected_affine_return": -row["pre_update_loss"],
        "source_kind": "pre_update_record",
        "source_update_step": row["step"],
    } for row in updates]
    trace.append({"completed_updates": 100, "expected_affine_return": -training["final_loss"],
                  "source_kind": "final_post_update_value", "source_update_step": None})
    # The requested untruncated 0..1 display is suitable for every observed value.
    values = ([row["expected_affine_return"] for row in trace]
              + [row["expected_missing_accuracy"] for row in exact]
              + [row["mean_missing_accuracy"] for row in actual])
    need(all(math.isfinite(value) and 0 <= value <= 1 for value in values),
         "an observed value would be hidden by the fixed 0..1 plotting range")
    return {
        "schema": "hepta.ndu.affine-results-figure-data.v1",
        "data_identities": INPUTS,
        "split": primary["split"],
        "scope": {
            "reused_development_data": True, "fresh_prospective_test": False,
            "new_training_runs": 1, "three_sampling_seeds_are_training_repeats": False,
            "training_contexts": 32, "development_contexts": 32,
            "error_bars": False, "population_significance_claim": False,
            "training_trace_is_sampled_output_quality": False,
            "complete_distribution_values_are_float64_not_interval_proofs": True,
        },
        "primary": primary,
        "training_trace": trace,
        "exact_distribution_development": exact,
        "observed_output_development": actual,
        "plotting_contract": {
            "arm_order": ARMS, "all_numeric_axis_ranges": [0.0, 1.0],
            "training_step_range": [0, 100],
            "bar_labels": "Python repr of retained binary64 accuracy, no display rounding",
            "rational_sample_accuracy": "Exact retained fractions are provided in this file",
            "curve_smoothing": False,
            "return_axis_caveat": "All observed affine returns lie in 0..1. This does not assert that negative affine returns are impossible.",
        },
    }


def style_axis(axis, numeric_direction):
    axis.set_axisbelow(True)
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.spines["bottom"].set_color("#9CA3AF")
    axis.spines["left"].set_color("#9CA3AF")
    axis.tick_params(colors="#374151", length=3)
    if numeric_direction == "x":
        axis.set_xlim(0, 1)
        axis.xaxis.set_major_locator(MultipleLocator(0.25))
        axis.xaxis.set_major_formatter(StrMethodFormatter("{x:.2f}"))
        axis.grid(axis="x", color="#E5E7EB", linewidth=0.7)
    else:
        axis.set_ylim(0, 1)
        axis.yaxis.set_major_locator(MultipleLocator(0.25))
        axis.yaxis.set_major_formatter(StrMethodFormatter("{x:.2f}"))
        axis.grid(axis="y", color="#E5E7EB", linewidth=0.7)


def normalize_svg_bytes(payload):
    """Canonical publication whitespace; preserve SVG commands and numbers."""
    lines = payload.decode("utf-8").splitlines()
    return ("\n".join(line.rstrip(" \t") for line in lines).rstrip("\n") + "\n").encode("utf-8")


def render(data):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.labelsize": 10,
        "axes.titlesize": 12, "xtick.labelsize": 9, "ytick.labelsize": 10,
        "svg.hashsalt": "hepta-ndu-affine-results-20261220-v1",
        "svg.fonttype": "path", "savefig.facecolor": "white",
    })
    fig, axes = plt.subplots(1, 3, figsize=(19.2, 7.2),
                             gridspec_kw={"width_ratios": [1.0, 1.02, 1.15]})
    fig.subplots_adjust(left=0.045, right=0.985, bottom=0.245, top=0.765, wspace=0.32)
    fig.suptitle("Finite conditional generator: one new affine training run",
                 x=0.045, y=0.965, ha="left", fontsize=18, fontweight="semibold", color="#111827")
    fig.text(0.045, 0.912,
             "Reused development data  |  historical 'sealed_test' split, 32 contexts  |  no fresh prospective test",
             ha="left", fontsize=11, color="#4B5563")

    trace = data["training_trace"]
    before = trace[:-1]
    final = trace[-1]
    ax = axes[0]
    ax.set_title("A  Training expected affine return\n32 training contexts; 100 Adam updates",
                 loc="left", pad=18)
    style_axis(ax, "y")
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_locator(MultipleLocator(25))
    ax.set_xlabel("Completed parameter updates")
    ax.set_ylabel("Expected accuracy minus fixed character fee")
    ax.plot([row["completed_updates"] for row in before],
            [row["expected_affine_return"] for row in before], color=COLORS[-1], linewidth=2.0,
            label="Pre-update records: steps 0–99")
    ax.plot([99, 100], [before[-1]["expected_affine_return"], final["expected_affine_return"]],
            color=COLORS[-1], linewidth=1.3, linestyle="--")
    ax.scatter([0], [before[0]["expected_affine_return"]], s=27,
               facecolor="white", edgecolor=COLORS[-1], zorder=4)
    ax.scatter([100], [final["expected_affine_return"]], s=57, marker="D",
               facecolor=COLORS[-1], edgecolor="white", linewidth=0.5, zorder=5,
               clip_on=False, label="Final value: step 100")
    ax.text(0.05, 0.53,
            "Initial return: " + repr(before[0]["expected_affine_return"]) + "\n"
            "Final return:   " + repr(final["expected_affine_return"]),
            transform=ax.transAxes, fontsize=9.2, linespacing=1.6, color="#374151")
    ax.legend(loc="lower left", frameon=False, fontsize=8.8, borderaxespad=0.4)

    y = np.arange(len(ARMS))
    ax = axes[1]
    ax.set_title("B  Complete conditional distribution\nExpected accuracy on reused development data",
                 loc="left", pad=18)
    style_axis(ax, "x")
    values = [row["expected_missing_accuracy"] for row in data["exact_distribution_development"]]
    ax.barh(y, values, height=0.54, color=COLORS, edgecolor="white", linewidth=0.4)
    ax.set_yticks(y, LABELS)
    ax.set_ylim(3.7, -0.7)
    ax.set_xlabel("Expected missing-character accuracy")
    for position, value in zip(y, values):
        ax.text(value + 0.015, position, repr(value), va="center", fontsize=8.7, color="#111827")

    ax = axes[2]
    ax.set_title("C  Actual generated outputs\nBridge: 96 draws; MAP: 32 outputs per arm",
                 loc="left", pad=18)
    style_axis(ax, "x")
    height, offset = 0.25, 0.16
    for position, (arm, color) in enumerate(zip(ARMS, COLORS)):
        for mode, shift, hatch in [("bridge", -offset, None), ("map", offset, "///")]:
            row = select_one(data["observed_output_development"], arm=arm, mode=mode)
            value = row["mean_missing_accuracy"]
            ax.barh(position + shift, value, height=height,
                    color=color if mode == "bridge" else "white", edgecolor=color,
                    linewidth=0.8, hatch=hatch)
            ax.text(value + 0.015, position + shift, repr(value), va="center",
                    fontsize=8.6, color="#111827")
    ax.set_yticks(y, LABELS)
    ax.set_ylim(3.7, -0.7)
    ax.set_xlabel("Observed missing-character accuracy")
    ax.legend(handles=[Patch(facecolor="#6B7280", edgecolor="#6B7280", label="Bridge (sampled)"),
                       Patch(facecolor="white", edgecolor="#6B7280", hatch="///", label="MAP (deterministic)")],
              loc="upper left", bbox_to_anchor=(0, -0.17), frameon=False, ncol=2,
              fontsize=8.8, handlelength=1.8, columnspacing=1.0)

    fig.text(0.045, 0.136,
             "Only affine is a new training run. Initial, NLL and entropic checkpoints and outputs are frozen historical controls.",
             fontsize=10, color="#374151")
    fig.text(0.045, 0.093,
             "Three sampling seeds are not training repeats. All four arms are retained; no error bars or population-significance claims.",
             fontsize=10, color="#374151")
    fig.text(0.045, 0.050,
             "Bar labels retain the stored binary64 values. Exact sampling fractions, all 101 training values and source identities accompany this figure.",
             fontsize=9.2, color="#4B5563")
    buffers = {}
    for extension in ("png", "svg"):
        buffer = io.BytesIO()
        metadata = ({"Software": "Matplotlib " + matplotlib.__version__}
                    if extension == "png" else {"Date": None, "Creator": "Matplotlib " + matplotlib.__version__})
        fig.savefig(buffer, format=extension, dpi=160, metadata=metadata)
        payload = buffer.getvalue()
        buffers["affine_results." + extension] = normalize_svg_bytes(payload) if extension == "svg" else payload
    plt.close(fig)
    return buffers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-root", type=Path,
                        default=Path(__file__).resolve().parents[1] / "execution_once")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    root, out = args.execution_root.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    for name in OUTPUT_NAMES:
        need(not (out / name).exists(), "existing figure output will not be overwritten: " + name)
    started = datetime.now(timezone.utc).isoformat()
    wall, cpu = time.perf_counter(), time.process_time()
    source_path = Path(__file__).resolve()
    source_identity = identity(source_path.read_bytes())
    summary, training, updates = read_inputs(root)
    data = extract(summary, training, updates)
    outputs = render(data)
    outputs["FIGURE_DATA.json"] = json_bytes(data)
    need(identity(source_path.read_bytes()) == source_identity, "plot source changed during rendering")
    for relative, expected in INPUTS.items():
        need(identity((root / relative).read_bytes()) == expected, "data changed during rendering")
    for name, payload in outputs.items():
        need(len(payload) <= 512000, "figure artifact exceeds repository blob-size policy: " + name)
        with (out / name).open("xb") as stream:
            stream.write(payload)
    metadata = {
        "schema": "hepta.ndu.affine-results-plot-execution.v1",
        "started_at_utc": started,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_identity": {"path": "plot_results.py", **source_identity},
        "data_identities": INPUTS,
        "output_identities": {name: identity(payload) for name, payload in outputs.items()},
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "matplotlib": matplotlib.__version__, "backend": matplotlib.get_backend(),
                        "font_family": "DejaVu Sans"},
        "rendering_wall_seconds": time.perf_counter() - wall,
        "rendering_cpu_seconds": time.process_time() - cpu,
        "timing_scope": "Plot input verification, extraction, rendering, and PNG/SVG/data writes; excludes this metadata write.",
        "scope": {"new_scientific_experiment": False, "training_calls": 0,
                  "generation_calls": 0, "scoring_calls": 0, "reference_label_files_read": 0,
                  "model_checkpoint_files_read": 0, "cloud_calls": 0,
                  "source_and_data_unchanged": True},
        "svg_whitespace_normalization": "After savefig, remove trailing ASCII spaces/tabs on each UTF-8 line and end the SVG with exactly one LF.",
        "reproduction": "Use identical pinned inputs. Binary image identity additionally depends on the recorded plotting environment; SVG timestamps and hash salt are fixed, and publication whitespace is normalized.",
    }
    with (out / "PLOT_METADATA.json").open("xb") as stream:
        stream.write(json_bytes(metadata))
    print(json.dumps({"completed": True, "source_identity": source_identity,
                      "output_identities": metadata["output_identities"],
                      "rendering_wall_seconds": metadata["rendering_wall_seconds"]}, sort_keys=True))


if __name__ == "__main__":
    main()
