"""Display every distinct frozen strategy on the complete MNIST evaluation."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main(args):
    paths = {"r2": args.reports / "r2/AGGREGATE.json",
             "r3": args.reports / "r3/JOINT_AGGREGATE.json",
             "diagnostics": args.reports / "DESCRIPTIVE_DIAGNOSTICS.json"}
    raw = {key: path.read_bytes() for key, path in paths.items()}
    reports = {key: json.loads(value) for key, value in raw.items()}
    seeds = reports["r2"]["checkpoint_seeds"]
    if seeds != reports["r3"]["checkpoint_seeds"] or seeds != [1103, 2207, 3301]:
        raise ValueError("Frozen checkpoint set changed")
    names = [("r2", name) for name in reports["r2"]["strategies"]]
    names += [("r3", name) for name in reports["r3"]["strategies"] if name != "original_RN_dynamic_F32"]
    labels = {
        "direct_root_only": "R2 root only", "direct_all_heads": "R2 all heads",
        "original_RN_dynamic": "Original RN dynamic", "matched_RN_joint_train": "Matched RN training",
        "static_STOP": "Static STOP", "static_T": "Static T", "static_TI": "Static T > I",
        "static_I": "Static I", "static_IT": "Static I > T",
        "joint_moment": "R3 moment training", "joint_expected_net": "R3 expected-net training",
        "initial_soft": "R3 initial soft policy",
    }
    records = []
    for study, name in names:
        strategy_index = reports[study]["strategies"].index(name)
        for seed_index, seed in enumerate(seeds):
            actual = reports["diagnostics"]["diagnostics"][study][str(seed)][name]["all"]
            if actual["rows"] != 10000:
                raise ValueError("Incomplete actual output population")
            records.append({"study": study, "strategy": name, "seed": seed,
                            "complete_law_root_ce": reports[study]["exact_benchmark_ce"][seed_index][strategy_index],
                            "actual_token_accuracy": actual["token_accuracy"],
                            "actual_mean_charged_linear_macs": actual["mean_selected_linear_macs"],
                            "actual_mean_joint_quality": actual["mean_joint_quality"],
                            "actual_mean_net_utility": actual["mean_actual_net"], "rows": actual["rows"]})
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "MNIST_Frozen_Strategy_Values.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none"})
    figure, axes = plt.subplots(1, 3, figsize=(14.0, 8.2), sharey=True,
                                gridspec_kw={"width_ratios": [1.3, 1.0, 1.1]})
    colors = ["#2864ad", "#c9732a", "#6b4d9c"]
    specs = [("complete_law_root_ce", "Complete-law root CE", 1.0),
             ("actual_token_accuracy", "Actual token accuracy (%)", 100.0),
             ("actual_mean_charged_linear_macs", "Actual charged MACs (thousands)", 0.001)]
    for axis, (metric, title, scale) in zip(axes, specs):
        for row, (study, name) in enumerate(names):
            values = np.array([record[metric] for record in records
                               if record["study"] == study and record["strategy"] == name]) * scale
            if name == "static_STOP":
                axis.axhspan(row - 0.45, row + 0.45, color="#e7f3ec", zorder=0)
            axis.hlines(row, values.min(), values.max(), color="#a4aab2", lw=1.2)
            for seed_index, value in enumerate(values):
                axis.scatter(value, row + (seed_index - 1) * 0.10, color=colors[seed_index], s=23, zorder=3,
                             label=str(seeds[seed_index]) if row == 0 else None)
            axis.scatter(values.mean(), row, color="#17232e", marker="D", s=19, zorder=4)
        axis.set_title(title, fontweight="bold", pad=14)
        axis.grid(axis="x", color="#dce2e7", lw=0.7)
        axis.tick_params(axis="y", length=0)
        axis.set_ylim(len(names) - .4, -.6)
    axes[0].set_yticks(range(len(names)), [labels[name] for _, name in names])
    axes[0].axvline(0, color="#5a6470", lw=.8)
    axes[1].axvline(10, color="#87939d", ls=":", lw=1)
    axes[1].text(10.08, -.48, "10% uniform reference", ha="left", va="top", fontsize=8, color="#59636d")
    axes[2].legend(title="Frozen seed", loc="lower right", frameon=False, fontsize=9)
    figure.suptitle("Frozen cross-dataset evaluation: quality and compute remain separate", fontsize=16,
                   fontweight="bold", x=.045, ha="left", y=.97)
    figure.text(.045, .915, "All 10,000 MNIST test inputs for each of three seeds  |  Static STOP has the highest root CE in every seed",
                color="#4f5964", fontsize=11)
    figure.text(.045, .055, "Dots show individual seeds; black diamonds are means of seed summaries. Gray spans are observed ranges, not confidence intervals.",
                color="#4f5964", fontsize=9)
    figure.text(.045, .027, "CE uses complete joint path laws. Accuracy and charged dense MACs use actual sampled outputs; other runtime costs are recorded separately.",
                color="#4f5964", fontsize=9)
    figure.subplots_adjust(left=.195, right=.98, top=.86, bottom=.13, wspace=.19)
    for extension in ("png", "pdf", "svg"):
        figure.savefig(args.output / ("MNIST_Frozen_Strategies_20261227." + extension), dpi=180, facecolor="white")
    plt.close(figure)
    provenance = {"schema": "hepta.ndu.frozen-evaluation-figure.v1",
                  "source_sha256": {key: hashlib.sha256(value).hexdigest() for key, value in raw.items()},
                  "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "all_distinct_strategies": names, "rows_per_checkpoint": 10000,
                  "duplicate_baseline_note": "R3 original_RN_dynamic_F32 has the same complete law as the displayed R2 baseline; its actual sampling stream differs.",
                  "meaning": "Descriptive complete frozen benchmark, without population or writer-independent inference"}
    (args.output / "EVALUATION_FIGURE_SOURCES.json").write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
