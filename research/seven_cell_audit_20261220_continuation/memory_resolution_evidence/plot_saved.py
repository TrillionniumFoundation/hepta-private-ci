"""Plot reviewed, retained memory probes without native calls or new trajectories."""

import argparse
import csv
import hashlib
import io
import json
import math
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

RESULT_PIN = "1ccf22649fb3f1aa369ffa2327a5750c3f7cf0605231e3e6ad92eaa2f4bae7a6"
REVIEW_PIN = "86d41662aac39da0f4a15d1317c473c38d3e3107562806dd0243bf98a72587cb"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    result_raw, review_raw = args.result.read_bytes(), args.review.read_bytes()
    if sha(result_raw) != RESULT_PIN or sha(review_raw) != REVIEW_PIN:
        raise ValueError("fixed reviewed result identity")
    result, review = json.loads(result_raw), json.loads(review_raw)
    if result["status"] != "PASS" or review["status"] != "PASS":
        raise ValueError("existing functional review must pass")
    cases = {row["case"]: row for row in review["cases"]}
    captured, data = {}, {}
    for case in result["cases"]:
        path = args.result.parent / (case["case"] + ".csv")
        raw = path.read_bytes()
        if sha(raw) != review["reviewed_input_sha256"][str(path)]:
            raise ValueError("reviewed CSV changed: " + str(path))
        captured[path] = raw
        data[case["case"]] = list(csv.DictReader(io.StringIO(raw.decode())))
    if len(data) != 8:
        raise ValueError("all eight fixed probes required")
    args.output.mkdir(parents=True, exist_ok=False)
    colors = ["#146c94", "#d37a14", "#537c3b", "#a24b8c"]
    ticks_values = [16, 64, 256, 512]
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
        }
    )
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.9), sharey=True)
    entries = []
    for axis, rotation in zip(axes, [0, 768], strict=True):
        for color, ticks in zip(colors, ticks_values, strict=True):
            name = f"rotation-{rotation}-ticks-{ticks}"
            rows = data[name]
            x = [0.0] + [float(row["elapsed"]) for row in rows]
            actual = [2.0] + [
                math.sqrt(int(row["gap_squared_q48"])) / (1 << 24) for row in rows
            ]
            be = [2.0] + [
                2 * float(row["unquantized_be_radius_binary64"]) for row in rows
            ]
            axis.plot(x, actual, color=color, lw=2, label=f"delta = {ticks / 256:g}")
            axis.plot(x, be, color=color, lw=1.2, ls="--", alpha=0.8)
            detail = cases[name]
            collision = detail["first_actual_collision_step"]
            fixed = detail["first_pair_fixed_point_step"]
            if collision is not None:
                axis.plot(
                    [collision * ticks / 256],
                    [0],
                    "X",
                    color=color,
                    ms=8,
                    zorder=5,
                    clip_on=False,
                )
            elif fixed is not None:
                axis.plot(
                    [fixed * ticks / 256],
                    [actual[fixed]],
                    "o",
                    color=color,
                    ms=6,
                    mfc="white",
                    mew=1.5,
                    zorder=5,
                )
            entries.append(
                {
                    "case": name,
                    "retained_points": len(rows),
                    "csv_sha256": sha(captured[args.result.parent / (name + ".csv")]),
                    "first_collision_step": collision,
                    "first_fixed_point_step": fixed,
                    "final_distance": actual[-1],
                }
            )
        rows = data[f"rotation-{rotation}-ticks-16"]
        axis.plot(
            [0] + [float(row["elapsed"]) for row in rows],
            [2] + [2 * float(row["continuous_radius_binary64"]) for row in rows],
            color="#222222",
            lw=1.5,
            ls=":",
        )
        axis.axhline(1 / (1 << 24), color="#999999", lw=0.8, ls="-.")
        axis.set(
            title=f"lambda = 0.5, omega = {rotation / 256:g}",
            xlabel="Physical elapsed time",
            xlim=(0, 32),
        )
        axis.set_yscale("symlog", linthresh=1e-8)
        axis.set_ylim(-3e-9, 3)
        axis.grid(True, alpha=0.18)
        axis.legend(loc="upper right", frameon=False, fontsize=9)
    axes[0].set_ylabel("Distance between two retained native states")
    fig.suptitle(
        "Time resolution changes decay, phase and quantized state retention",
        y=0.98,
        fontsize=15,
        fontweight="bold",
    )
    handles = [
        Line2D([0], [0], color="#333333", lw=2, label="Native Q24"),
        Line2D([0], [0], color="#333333", ls="--", label="Unquantized BE"),
        Line2D([0], [0], color="#333333", ls=":", label="Continuous dynamics"),
        Line2D([0], [0], color="#999999", ls="-.", label="One Q24 unit"),
        Line2D(
            [0],
            [0],
            marker="o",
            color="#333333",
            mfc="white",
            ls="",
            label="First retained fixed transition",
        ),
        Line2D(
            [0], [0], marker="X", color="#333333", ls="", label="Actual state collision"
        ),
    ]
    fig.legend(
        handles=handles,
        loc="lower center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 0.075),
        fontsize=9,
    )
    fig.text(
        0.5,
        0.025,
        "Eight fixed operator probes; 1,376 original native calls. "
        "Nonzero residues do not establish usable task memory.\n"
        "All plotted trajectories were retained and independently checked; "
        "analytic curves are binary64 diagnostics, not formal bounds.",
        ha="center",
        fontsize=9,
        color="#444444",
    )
    fig.subplots_adjust(left=0.09, right=0.98, top=0.87, bottom=0.29, wspace=0.13)
    outputs = []
    for extension in ("png", "svg"):
        path = args.output / ("Hepta_Memory_Resolution_20261220." + extension)
        fig.savefig(path, dpi=180, facecolor="white")
        outputs.append(
            {
                "path": path.name,
                "bytes": path.stat().st_size,
                "sha256": sha(path.read_bytes()),
            }
        )
    plt.close(fig)
    if args.result.read_bytes() != result_raw or args.review.read_bytes() != review_raw:
        raise ValueError("result/review changed during plotting")
    if any(path.read_bytes() != raw for path, raw in captured.items()):
        raise ValueError("retained trajectory changed during plotting")
    receipt = {
        "schema": "hepta.memory-resolution.plot.v1",
        "status": "PASS",
        "source_sha256": sha(Path(__file__).read_bytes()),
        "result_sha256": RESULT_PIN,
        "review_sha256": REVIEW_PIN,
        "cases": entries,
        "outputs": outputs,
        "new_native_calls": 0,
        "new_targets": 0,
        "new_trajectories": 0,
        "plot_transform": "sqrt(saved gap_squared_q48)/2^24; saved radii times2",
        "wall_ns": time.perf_counter_ns() - wall,
        "cpu_ns": time.process_time_ns() - cpu,
        "matplotlib_version": matplotlib.__version__,
    }
    with (args.output / "PLOT_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
