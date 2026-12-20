"""Plot sealed summaries without fitting, new labels or native execution."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

RESULT_PIN = "5312d40fe5df88dbff22384f99dc0f5c82fd4ac7a69391ce8581a5be0494d45e"
REVIEW_PIN = "784ef53c3a9ecf1669f2e006ea4a87e4e636c49b264481d3597564a4eeca12ec"


def read_pinned(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("pinned study/review differs")
    return json.loads(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = read_pinned(args.result, RESULT_PIN)
    review = read_pinned(args.review, REVIEW_PIN)
    if (
        result["status"] != "PASS"
        or review["status"] != "PASS_OFFLINE_INDEPENDENT_REVIEW"
        or review["external_pins"]["result"] != RESULT_PIN
    ):
        raise ValueError("completed independent review is required")
    args.output.mkdir(parents=True, exist_ok=False)
    os.environ.setdefault("MPLCONFIGDIR", str(args.output / ".mpl-cache"))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summary = result["summary"]
    amplitudes = [0, 83886, 838861, 3355443]
    arms = [
        ("ordinary_native_ls", "Ordinary LS", "#0072B2", "o"),
        ("known_noise_host_correction", "Known-noise correction", "#D55E00", "s"),
        ("instrument_u_host", "Instrumental variables", "#009E73", "^"),
        ("old_source", "Old parameters", "#888888", ""),
        ("zero_output", "Zero-output baseline", "#AA77AA", ""),
    ]
    plt.rcParams.update(
        {"font.size": 10, "axes.spines.top": False, "axes.spines.right": False}
    )
    figure, axes = plt.subplots(
        1, 2, figsize=(12, 5.7), gridspec_kw={"width_ratios": [1.15, 1]}
    )
    exported = {
        "result_sha256": RESULT_PIN,
        "review_sha256": REVIEW_PIN,
        "mse": {},
        "paired": {},
    }
    for key, label, color, marker in arms:
        values = [
            summary["mse"][key]["by_amplitude"][str(a)]["value"] for a in amplitudes
        ]
        exported["mse"][key] = values
        axes[0].plot(
            [a / (1 << 24) for a in amplitudes],
            values,
            color=color,
            marker=marker,
            label=label,
            linewidth=1.7,
            linestyle="-" if marker else "--",
            markersize=5,
        )
    axes[0].set(
        xlabel="Observation-noise amplitude",
        ylabel="Held-out state MSE (lower is better)",
        title="All four prespecified amplitudes",
    )
    axes[0].set_xscale("symlog", linthresh=0.005)
    axes[0].set_yscale("symlog", linthresh=1e-8)
    axes[0].set_xticks([0, 0.005, 0.05, 0.2], ["0", "0.005", "0.05", "0.2"])
    axes[0].set_ylim(-1e-9, 0.6)
    axes[0].legend(loc="lower right", frameon=True, fontsize=8.6)
    axes[0].grid(alpha=0.2, which="both")
    primary = summary["primary"]
    secondary = next(
        row
        for row in summary["predeclared_secondary"]
        if row["first"] == "instrument_u_host" and row["minus"] == "ordinary_native_ls"
    )
    for comparison, label, color, marker, offset in [
        (primary, "Correction minus LS", "#D55E00", "s", -0.08),
        (secondary, "IV minus LS", "#009E73", "^", 0.08),
    ]:
        deltas = [row["delta"]["value"] for row in comparison["per_seed"]]
        exported["paired"][comparison["first"]] = deltas
        axes[1].scatter(
            [i + offset for i in range(8)],
            deltas,
            color=color,
            marker=marker,
            label=label,
            s=42,
        )
        axes[1].axhline(
            comparison["mean"]["value"], color=color, linestyle=":", linewidth=1.2
        )
    axes[1].axhline(0, color="#333333", linewidth=1)
    axes[1].set(
        xlabel="Independent seed",
        ylabel="Paired change in MSE",
        title="Prespecified nonzero-noise average",
    )
    axes[1].set_xticks(range(8))
    axes[1].legend(loc="lower right", frameon=False)
    axes[1].grid(axis="y", alpha=0.2)
    figure.suptitle(
        "Sealed noisy-state identification: complete results", fontweight="bold", y=0.98
    )
    figure.text(
        0.05,
        0.075,
        "8 seeds, 32 cases. Each seed averages three nonzero amplitudes before comparison.\n"
        "Low-noise IV has worse mean MSE than LS; improvements are strongest at the highest noise.\n"
        "Fixed synthetic dynamics; host correction/IV; no macro-task, compute-matched or RSI claim.",
        fontsize=9,
        color="#444444",
        va="bottom",
    )
    figure.subplots_adjust(left=0.08, right=0.98, bottom=0.25, top=0.86, wspace=0.3)
    outputs = []
    for suffix in ["png", "svg"]:
        path = args.output / ("Hepta_Known_Noise_20261220." + suffix)
        figure.savefig(path, dpi=200, facecolor="white")
        outputs.append(
            {
                "path": path.name,
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    plt.close(figure)
    read_pinned(args.result, RESULT_PIN)
    read_pinned(args.review, REVIEW_PIN)
    exported["amplitudes_q24"] = amplitudes
    (args.output / "PLOT_DATA.json").write_text(json.dumps(exported, indent=2) + "\n")
    receipt = {
        "schema": "hepta.known-noise.plot.v1",
        "status": "PASS",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "result_sha256": RESULT_PIN,
        "review_sha256": REVIEW_PIN,
        "files": outputs,
        "new_native_calls": 0,
        "new_labels": 0,
        "fit_or_metric_recomputations": 0,
        "wall_ns": time.perf_counter_ns() - started,
        "cpu_ns": time.process_time_ns() - cpu,
        "matplotlib_version": matplotlib.__version__,
    }
    (args.output / "PLOT_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
