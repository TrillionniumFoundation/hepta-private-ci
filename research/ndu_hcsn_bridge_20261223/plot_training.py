"""Plot retained nine-run results and an explicit post-hoc algebraic diagnostic."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ARMS = ("plain_mlp", "phase_fixed", "phase_trainable")
LABELS = ("Plain MLP", "Fixed phase", "Trainable phase")
COLORS = ("#275DAD", "#777C85", "#C45716")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(analysis, output):
    summary_path = analysis/"AUDIT_SUMMARY.json"
    summary = json.loads(summary_path.read_text())
    if (not summary["passed"] or summary["distinct_test_image_ids"] != 360
            or summary["verified_epoch_checkpoints"] != 45):
        raise ValueError("Complete frozen independent analysis is required")
    for name, expected in summary["output_sha256"].items():
        if digest(analysis/name) != expected:
            raise ValueError("Independent result changed: "+name)
    with np.load(analysis/"paired_test_metrics.npz", allow_pickle=False) as z:
        seeds, arms = z["seed"].tolist(), z["arm"].tolist()
        if seeds != [1103, 2207, 3301] or tuple(arms) != ARMS:
            raise ValueError("Frozen seed and arm order required")
        p, mse, quality = (z[name].copy() for name in
            ("expected_correct_label_probability", "weighted_pixel_mse", "expected_joint_quality"))
    if max(np.max(np.abs(quality-p*(1-mse))), 0) > 1e-12:
        raise ValueError("Joint quality definition differs")
    decompositions = []
    for left, right in ((2, 1), (2, 0), (1, 0)):
        probability_part = (p[:, left]-p[:, right])*(1-(mse[:, left]+mse[:, right])/2)
        image_part = -(mse[:, left]-mse[:, right])*(p[:, left]+p[:, right])/2
        difference = quality[:, left]-quality[:, right]
        residue = float(np.max(np.abs(difference-probability_part-image_part)))
        if residue > 1e-12:
            raise ArithmeticError("Symmetric algebraic identity failed")
        for index, seed in enumerate(seeds+["pooled"]):
            pick = (lambda value: value[index]) if index < 3 else (lambda value: value.mean(0))
            decompositions.append(dict(left=ARMS[left], right=ARMS[right], seed=seed,
                distinct_images=360, delta_quality=float(pick(difference).mean()),
                correct_probability_component=float(pick(probability_part).mean()),
                reconstruction_component=float(pick(image_part).mean()),
                maximum_row_identity_residual=residue))
    with (analysis/"costs_and_updates.csv").open() as handle:
        costs = list(csv.DictReader(handle))
    curves = {arm: np.asarray([row["validation_quality_by_epoch"]
        for row in summary["checkpoint_selection_and_parameter_changes"] if row["arm"] == arm]) for arm in ARMS}
    cost_summary = []
    for arm in ARMS:
        chosen = [row for row in costs if row["arm"] == arm]
        cost_summary.append(dict(arm=arm,
            mean_training_seconds=float(np.mean([float(row["training_wall_seconds"]) for row in chosen])),
            mean_test_forward_ms_per_row=float(np.mean([
                float(row["selected_test_model_forward_seconds_per_row"])*1000 for row in chosen]))))
    diagnostic = dict(schema="hepta.ndu.hcsn-bridge.posthoc-algebra-and-plots.v1",
        independent_summary_sha256=digest(summary_path), source_sha256=digest(Path(__file__)),
        posthoc_after_all_training_results=True, model_or_policy_changed=False,
        new_training=False, distinct_test_images=360, fixed_generator_initializations=3,
        symmetric_identity="delta G = delta p * (1 - (mA+mB)/2) - delta m * (pA+pB)/2",
        causal_attribution_claim=False, new_hypothesis_test_or_interval=False,
        decompositions=decompositions, current_implementation_cost=cost_summary,
        validation_curve_bands="Minimum and maximum across three fixed initializations, not confidence intervals",
        test_timing="One retained selected-test evaluation per seed; not a repeated matched-kernel benchmark")
    output.mkdir(parents=True, exist_ok=False)
    (output/"posthoc_diagnostics.json").write_text(json.dumps(diagnostic, indent=2, allow_nan=False)+"\n")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 3, figsize=(17.2, 4.8), layout="constrained")
    for arm, label, color in zip(ARMS, LABELS, COLORS):
        value = curves[arm]
        axes[0].plot(range(5), value.mean(0), marker="o", label=label, color=color)
        axes[0].fill_between(range(5), value.min(0), value.max(0), color=color, alpha=.10)
    axes[0].set(title="Validation: all five saved epochs", xlabel="Epoch", ylabel="Expected joint quality G")
    axes[0].set_xticks(range(5)); axes[0].legend(loc="lower right", fontsize=9)
    labels = [str(seed) for seed in seeds]+["Mean"]
    for offset, right, label, color in ((-.18, 1, "Trainable - fixed", "#21825D"),
                                       (.18, 0, "Trainable - plain", "#A43C59")):
        values = (quality[:, 2]-quality[:, right]).mean(1)
        axes[1].bar(np.arange(4)+offset, [*values, values.mean()], .34, label=label, color=color)
    axes[1].axhline(0, color="#333333", linewidth=.8)
    axes[1].set_xticks(range(4), labels)
    axes[1].set(title="Test: primary and secondary differences", xlabel="Fixed generator initialization", ylabel="Paired difference in expected G")
    axes[1].legend(fontsize=9, loc="lower right")
    values = [row["mean_training_seconds"] for row in cost_summary]
    axes[2].bar(LABELS, values, color=COLORS, width=.65)
    axes[2].set_yscale("log")
    axes[2].set_ylim(.07, 90)
    axes[2].set(title="Current implementations: training cost", ylabel="Seconds per four-epoch run (log scale)")
    for index, value in enumerate(values):
        axes[2].text(index, value*1.15, f"{value:.3f}s", ha="center", va="bottom")
    fig.suptitle("Encoder initial state -> phase dynamics -> token and image heads", fontsize=15)
    png, svg = output/"three_arm_training.png", output/"three_arm_training.svg"
    fig.savefig(png, dpi=180)
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines())+"\n")
    plt.close(fig)
    files = {path.name: dict(bytes=path.stat().st_size, sha256=digest(path)) for path in output.iterdir()}
    (output/"manifest.json").write_text(json.dumps(dict(files=files, summary_sha256=digest(summary_path),
        plot_source_sha256=digest(Path(__file__))), indent=2)+"\n")
    print(json.dumps(dict(output=str(output), files=files, pooled=[r for r in decompositions if r["seed"] == "pooled"]), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    main(args.analysis, args.output)
