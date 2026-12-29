#!/usr/bin/env python3
"""Plot saved, sealed scalar-readout results without fitting or reevaluation."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import LogLocator


EXPECTED = {
    "RESULTS.local.json": "41af96263173d9988b1f66db7290482249efc9b766ec3e8ace96842512bcccc5",
    "SELECTION.lock.json": "8dc8cb5c5488c133e44345cdc64149643386800122e9b9377d5cf101428a5675",
    "PROTOCOL.json": "81681aff51d58f45a136e4a43e92a78cafcffbedd299d1ef22b85666ecacfefa",
    "qualify.py": "e4bc701f791bfbe36dc3c05b4213c26439d56f2b42e51704ebb565e82d5f0dc0",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    here = Path(__file__).resolve().parent
    repo = here.parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path,
                        default=repo / "tools/hcsn/theta_edit_selection_20261229")
    parser.add_argument("--output", type=Path,
                        default=here / "HCSN_Direct_Edit_Selection_20261229.png")
    parser.add_argument("--dpi", type=int, default=180)
    args = parser.parse_args()
    def artifact_path(path):
        resolved = Path(path).resolve()
        return resolved.relative_to(repo).as_posix() if resolved.is_relative_to(repo) else str(resolved)
    sources = {}
    for name, expected in EXPECTED.items():
        path = args.experiment / name
        source_name = artifact_path(path)
        sources[source_name] = sha(path)
        if sources[source_name] != expected:
            raise RuntimeError("Frozen source or receipt SHA mismatch: " + str(path))
    result = json.loads((args.experiment / "RESULTS.local.json").read_text())
    lock = json.loads((args.experiment / "SELECTION.lock.json").read_text())
    protocol = json.loads((args.experiment / "PROTOCOL.json").read_text())
    if result["fresh_holdout"]["evaluation_passes"] != 1:
        raise RuntimeError("Expected the sealed single holdout evaluation")
    legacy = next(row for row in result["all_candidates"]
                  if row["id"] == "original_unregularized")
    selected = result["selected_training_and_validation"]
    names = ["original_baseline", "original_unregularized", "locked_selected"]
    summaries = [result["baseline"], legacy, selected]
    counts = [result["counts"]["training_rows"], result["counts"]["validation_rows"],
              result["fresh_holdout"]["count"]]
    mean_errors = np.array([
        [row["train"]["mse"], row["validation"]["mse"],
         result["fresh_holdout"]["metrics"][name]["mse"]]
        for row, name in zip(summaries, names)])
    for j, name in enumerate(names):
        values = [summaries[j]["train"], summaries[j]["validation"],
                  result["fresh_holdout"]["metrics"][name]]
        if not np.allclose(mean_errors[j], [v["sse"] / n for v, n in zip(values, counts)],
                           rtol=1e-13, atol=0.0):
            raise RuntimeError("SSE/sample-count normalization mismatch")
    heldout = result["fresh_holdout"]
    dates, truth = np.array(heldout["dates"]), np.array(heldout["targets"])
    order = np.argsort(dates)
    absolute_errors = np.array([
        np.abs(np.array(heldout["predictions"][name]) - truth) for name in names])
    if dates.size != counts[2] or not np.allclose(
            np.mean(absolute_errors ** 2, axis=1), mean_errors[:, 2], rtol=1e-13, atol=0.0):
        raise RuntimeError("Saved prediction/summary mismatch")
    minimum_weight = float(min(lock["selected_candidate"]))
    negative_weight_count = int(np.count_nonzero(np.asarray(lock["selected_candidate"]) < 0))
    zero_count = int(np.count_nonzero(absolute_errors == 0))
    positive_minimum = float(np.min(absolute_errors[absolute_errors > 0]))
    error_floor = min(1e-16, 10 ** np.floor(np.log10(positive_minimum)))
    display_errors = np.maximum(absolute_errors, error_floor)

    blue, red, green = "#647C94", "#BF3A4A", "#128874"
    colors, labels = [blue, red, green], ["Original baseline", "Original unregularized", "Selected ridge"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5,
                         "axes.labelsize": 11.5, "axes.titlesize": 12,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#718093", "text.color": "#1E3040",
                         "axes.labelcolor": "#1E3040", "savefig.facecolor": "white"})
    fig = plt.figure(figsize=(13.8, 7.8))
    fig.text(.065, .95, "HCSN direct readout selection: a fixed scalar target", fontsize=20, weight="bold")
    fig.text(.065, .895,
             r"Same known target: $f(t)=\operatorname{erfcx}(\sqrt{t})+0.05\,t(t-0.2)/(1+t)^3$",
             fontsize=12)
    fig.text(.065, .852,
             "151 frozen features  |  14 predeclared proposals (1 rejected before validation)  |  New holdout evaluated once",
             fontsize=10.7, color="#526475")
    left = fig.add_axes([.073, .30, .405, .475])
    right = fig.add_axes([.565, .30, .39, .475])
    left.set_title("A  Mean squared error on the same three splits", loc="left", pad=15, weight="bold")
    groups, width, mse_floor = np.arange(3) * 1.1, .235, 1e-18
    for j, (label, color) in enumerate(zip(labels, colors)):
        positions = groups + (j - 1) * width
        left.bar(positions, mean_errors[j] - mse_floor, width=width * .9,
                 bottom=mse_floor, color=color, zorder=3)
        for column, (position, value) in enumerate(zip(positions, mean_errors[j])):
            label_factor = 12 if column == 0 and j == 2 else 2.5
            left.text(position, value * label_factor, f"{value:.1e}", ha="center", va="bottom",
                      fontsize=8.2, color=color)
    left.set_yscale("log")
    left.set_ylim(mse_floor, 1)
    left.set_xlim(-.5, groups[-1] + .5)
    left.set_xticks(groups, [f"Train\n(n={counts[0]})", f"Validation\n(n={counts[1]})",
                            f"New holdout\n(n={counts[2]})"])
    left.set_ylabel("MSE = SSE / sample count (log scale)")
    left.yaxis.set_major_locator(LogLocator(base=10, numticks=7))
    left.grid(axis="y", color="#DEE5EB", linewidth=.8, zorder=0)

    right.set_title("B  All 1,024 new holdout points, sorted by time", loc="left", pad=15, weight="bold")
    right.axvspan(1e-2, 1e2, color="#DDE6ED", alpha=.35, zorder=0)
    styles = ["-", "--", "-"]
    for j, (color, style) in enumerate(zip(colors, styles)):
        right.loglog(dates[order], display_errors[j, order], color=color,
                     linestyle=style, linewidth=1.15 if j != 2 else 1.35, alpha=.95)
    right.set_xlim(1e-3, 1e3)
    right.set_ylim(10 ** np.floor(np.log10(positive_minimum)) / 2, 2)
    right.set_xlabel("Time t (log scale)")
    right.set_ylabel("Absolute prediction error (log scale)")
    right.grid(axis="y", color="#DEE5EB", linewidth=.8)
    right.text(.5, .965, "Shaded: training time interval", transform=right.transAxes,
               ha="center", va="top", fontsize=9.5, color="#526475")
    legend = [Line2D([0], [0], color=color, linewidth=3, linestyle=style, label=label)
              for color, style, label in zip(colors, styles, labels)]
    fig.legend(handles=legend, loc="lower left", bbox_to_anchor=(.065, .194),
               frameon=False, ncol=3, columnspacing=2.4, handlelength=2.8, fontsize=11)
    constraints = result["actual_selected_constraints"]
    fig.text(.065, .14,
             f"Validation selected ridge = 1e-8.  Actual anchor drift: {constraints['maximum_absolute_anchor_drift']:.2e}.  "
             f"Update norm: {constraints['update_norm']:.5f}.", fontsize=10.8)
    fig.text(.065, .095,
             f"Signed readout: {negative_weight_count} negative coefficients (minimum = {minimum_weight:.2e}); positive spectral weights are not retained.",
             fontsize=10.8, color=red, weight="bold")
    fig.text(.065, .046,
             "Synthetic scalar target and fixed features; no model activation, semantic capability, or end-to-end training advantage measured.",
             fontsize=10.3, color="#526475")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=args.dpi, pil_kwargs={"compress_level": 9})
    plt.close(fig)
    if args.output.stat().st_size >= 500000:
        raise RuntimeError("PNG exceeded the declared 500 KB budget")
    manifest = dict(figure=artifact_path(args.output), path_base="repository_root", png_bytes=args.output.stat().st_size,
                    dpi=args.dpi, png_sha256=sha(args.output), plot_source_sha256=sha(__file__),
                    sources=sources, selected_id=result["selected_id"],
                    sample_counts=counts, series_order=names, mse_by_series=mean_errors.tolist(),
                    holdout_evaluation_passes=heldout["evaluation_passes"],
                    holdout_predictions_reused=True, new_feature_evaluations=0,
                    holdout_seed=protocol["fresh_holdout"]["seed"],
                    validation_seed=protocol["validation"]["seed"],
                    minimum_selected_coefficient=minimum_weight,
                    negative_selected_coefficient_count=negative_weight_count,
                    actual_selected_constraints=constraints,
                    display_zero_error_floor=error_floor, zero_errors=zero_count,
                    recovery_integrity=dict(
                        recovered_source_sha256=EXPECTED["qualify.py"],
                        recovered_protocol_sha256=EXPECTED["PROTOCOL.json"],
                        recovered_source_and_protocol_match_original_disk_files=True,
                        original_complete_result_and_selection_lock_sha256_verified=True),
                    original_failure_figure_modified=False,
                    versions=dict(numpy=np.__version__, matplotlib=matplotlib.__version__),
                    scope="Known synthetic scalar target; heldout predictions were read from sealed original JSON, not reevaluated.")
    args.output.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
