"""Read sealed training traces and scores; create post hoc descriptive figures.

No project model, generator, optimizer, or calibration function is imported.
This does not change the predeclared experiment or add a success threshold.
"""

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--candidate-pin", required=True)
    parser.add_argument("--result-pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.root.resolve(), args.output.resolve()
    if output == root or output.is_relative_to(root) or root.is_relative_to(output):
        raise ValueError("output must be a new directory outside sealed inputs")
    started = time.perf_counter()
    reads = {}

    def read(path, expected):
        data = path.read_bytes()
        if digest(data) != expected:
            raise ValueError(f"pinned input differs: {path.name}")
        reads[str(path.relative_to(root))] = expected
        return json.loads(data)

    seal = read(root / "CANDIDATE_SEAL.json", args.candidate_pin)
    result = read(root / "RESULT.json", args.result_pin)
    report = read(root / "REPORT.json", result["report_sha256"])
    if result["fixture"] or seal["fixture"] or len(seal["cases"]) != 24:
        raise ValueError("the fixed 24-case formal result is required")
    names = {
        "ordinary26": "TRACE_ORDINARY_NEW.json",
        "parallel_joint": "TRACE_PARALLEL.json",
        "coupled_joint": "TRACE_COUPLED.json",
    }
    rows = []
    for entry in seal["cases"]:
        case = entry["case"]
        directory = root / "cases" / case["name"]
        index = read(directory / "INDEX.json", entry["index_sha256"])
        row = {"case": case, "arms": {}}
        for arm, name in names.items():
            trace = read(directory / name, index["files"][name]["sha256"])
            row["arms"][arm] = {
                "final_weighted_training_bce": trace["final"]["prediction_loss"],
                "new_training_dense_mac": trace["costs"]["dense_mac"],
                "trace_sha256": index["files"][name]["sha256"],
            }
        rows.append(row)
    seeds = sorted({row["case"]["seed"] for row in rows})
    if len(seeds) != 8:
        raise ValueError("sampling unit must remain eight seeds")
    summaries = {}
    for arm in names:
        losses = [row["arms"][arm]["final_weighted_training_bce"] for row in rows]
        by_seed = [
            {
                "seed": seed,
                "mean": statistics.mean(
                    row["arms"][arm]["final_weighted_training_bce"]
                    for row in rows
                    if row["case"]["seed"] == seed
                ),
            }
            for seed in seeds
        ]
        summaries[arm] = {
            "mean_training_bce": statistics.mean(losses),
            "median_case_training_bce": statistics.median(losses),
            "minimum_case_training_bce": min(losses),
            "maximum_case_training_bce": max(losses),
            "training_by_seed": by_seed,
            "fresh_gaussian_raw_bce": report["groups"]["gaussian"][arm + ":raw"][
                "mean"
            ]["nll"],
            "new_training_dense_mac_mean": statistics.mean(
                row["arms"][arm]["new_training_dense_mac"] for row in rows
            ),
        }
    output.mkdir(parents=True, exist_ok=False)
    diagnostic = {
        "schema": "hepta.macro-replay-posthoc-training-diagnostic.v1",
        "scope": "descriptive comparison after sealed confirmation; no causal isolation",
        "sampling_units": 8,
        "cases": rows,
        "summaries": summaries,
        "candidate_pin": args.candidate_pin,
        "result_pin": args.result_pin,
        "new_data": False,
        "model_calls": 0,
        "optimizer_calls": 0,
        "calibration_refits": 0,
        "input_sha256": reads,
    }
    (output / "TRAINING_DIAGNOSTIC.json").write_text(
        json.dumps(diagnostic, sort_keys=True, indent=2) + "\n"
    )
    plot(report, summaries, output)
    if any(digest((root / path).read_bytes()) != pin for path, pin in reads.items()):
        raise ValueError("sealed inputs changed during diagnostics")
    manifest = {
        "status": "PASS",
        "read_only_inputs_unchanged": True,
        "script_sha256": digest(Path(__file__).read_bytes()),
        "files": {
            p.name: digest(p.read_bytes()) for p in output.iterdir() if p.is_file()
        },
        "wall_seconds": time.perf_counter() - started,
    }
    (output / "ARTIFACT_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "status": "PASS",
                "summaries": summaries,
                "wall_seconds": manifest["wall_seconds"],
            }
        )
    )


def plot(report, summaries, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.dpi": 140,
            "savefig.dpi": 180,
            "font.family": "DejaVu Sans",
        }
    )
    arms = ["ordinary26", "parallel_joint", "coupled_joint"]
    labels = ["Ordinary26", "Parallel", "Coupled"]
    colors = ["#24778b", "#8771ad", "#c35443"]
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.2))
    ax = axes[0, 0]
    for i, (arm, color) in enumerate(zip(arms, colors, strict=True)):
        a, b = (
            summaries[arm]["mean_training_bce"],
            summaries[arm]["fresh_gaussian_raw_bce"],
        )
        ax.plot([i, i], [a, b], color=color, linewidth=2)
        ax.scatter([i], [a], marker="o", color=color, s=55)
        ax.scatter([i], [b], marker="s", color=color, s=55)
        ax.annotate(f"{a:.3f}", (i, a), xytext=(8, 0), textcoords="offset points")
        ax.annotate(f"{b:.3f}", (i, b), xytext=(8, 0), textcoords="offset points")
    ax.set(
        xticks=range(3),
        xticklabels=labels,
        xlim=(-0.5, 2.8),
        ylim=(-0.1, 2.9),
        ylabel="Raw NLL (lower is better)",
        title="A   Fits training; misses fresh Gaussian data",
    )
    ax.text(
        0.02,
        0.94,
        "circle: training   square: held-out",
        transform=ax.transAxes,
        va="top",
    )
    ax = axes[0, 1]
    for arm, color, label in zip(
        ["ordinary26", "coupled_joint"],
        [colors[0], colors[2]],
        [labels[0], labels[2]],
        strict=True,
    ):
        values = report["groups"]["new"][arm + ":calibrated"]["seeds"]
        ax.plot(range(1, 9), [v["nll"] for v in values], "o-", color=color, label=label)
    ax.axhline(0.6931471805599453, color="#777777", linestyle="--", label="Uniform")
    ax.set(
        xlabel="Fixed seed index",
        ylabel="Calibrated NLL",
        xticks=range(1, 9),
        title="B   Strong ordinary control wins all 8 seeds",
    )
    ax.legend(frameon=False, loc="lower right")
    ax = axes[1, 0]
    frozen = report["groups"]["old"]["frozen_joint:calibrated"]["seeds"]
    learned = report["groups"]["old"]["coupled_joint:calibrated"]["seeds"]
    differences = [b["nll"] - a["nll"] for a, b in zip(frozen, learned, strict=True)]
    ax.bar(
        range(1, 9),
        differences,
        color=[colors[2] if d > 0 else colors[0] for d in differences],
    )
    ax.axhline(0, color="#555555", linewidth=0.8)
    ax.set(
        xlabel="Fixed seed index",
        ylabel="Coupled minus frozen old-task NLL",
        title="C   Old-task retention still fails in 7 seeds",
        xticks=range(1, 9),
    )
    ax = axes[1, 1]
    costs = [summaries[a]["new_training_dense_mac_mean"] / 1e6 for a in arms]
    ax.bar(labels, costs, color=colors)
    for i, value in enumerate(costs):
        ax.text(i, value + 1.2, f"{value:.2f} M", ha="center")
    ax.set(
        ylabel="New-stage dense MAC per case (million)",
        ylim=(0, 59),
        title="D   Coupled uses 41.9 times the ordinary MAC",
    )
    for ax in axes.flat:
        ax.grid(axis="y", alpha=0.15)
        ax.set_axisbelow(True)
    fig.suptitle(
        "Hepta: sealed common-information replay experiment", fontsize=16, y=0.995
    )
    fig.text(
        0.5,
        0.005,
        "24 cases grouped into 8 seeds; descriptive results, no confidence claim. "
        "Training uses 64 old + 24 new rows; all outcomes retained.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 0.965))
    for extension in ("png", "svg", "pdf"):
        fig.savefig(output / ("Hepta_Macro_Replay_Diagnostics_20261220." + extension))
    plt.close(fig)


if __name__ == "__main__":
    main()
