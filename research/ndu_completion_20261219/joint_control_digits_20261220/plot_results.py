"""Render the fixed numerical results and the first twelve unfiltered test cases."""
import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np

ARMS = ("controller_only", "supervised_controller", "joint", "joint_frozen_encoder")
LABELS = ("Actor only", "Supervised + actor", "Joint NDU", "Frozen encoder")
SEEDS = ("1103", "2207", "3301")
COLORS = ("#1982a2", "#8d67ad", "#df9850")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError(args.output_dir)
    args.output_dir.mkdir(parents=True)
    os.environ.setdefault("MPLCONFIGDIR", str(args.output_dir / "matplotlib-cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    root = args.bundle
    summary_path = root / "run/summary/summary.json"
    result = json.loads(summary_path.read_text())
    if result["test_unique_image_count"] != 360 or result["training_seed_count"] != 3:
        raise ValueError("unexpected fixed result population")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.labelcolor": "#263445", "text.color": "#263445",
                         "figure.facecolor": "white", "axes.facecolor": "white"})
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.4))
    for i, (arm, label) in enumerate(zip(ARMS, LABELS)):
        for j, seed in enumerate(SEEDS):
            values = result["runs"][seed][arm]
            x = i + (j - 1) * 0.14
            dynamic = values["learned_expected"]["utility"]
            static = values["selected_static"]["utility"]
            axes[0].plot([x, x], [dynamic, static], color=COLORS[j], alpha=0.55, lw=1.5)
            axes[0].scatter(x, dynamic, marker="o", color=COLORS[j], s=40,
                            label="Dynamic" if i == j == 0 else None)
            axes[0].scatter(x, static, marker="D", facecolor="white", edgecolor=COLORS[j], s=40,
                            label="Validation-selected static" if i == j == 0 else None)
    axes[0].set_xticks(range(4), LABELS, rotation=13, ha="right")
    axes[0].set_ylabel("Expected net utility J")
    axes[0].set_title("A  Training changes and same-model allocation", loc="left", fontweight="bold")
    axes[0].grid(axis="y", alpha=0.18)
    axes[0].legend(frameon=False, loc="lower right", fontsize=9)

    contrasts = (
        ("Joint vs supervised\n(both dynamic)", lambda r: r["joint"]["learned_expected"]["utility"] -
         r["supervised_controller"]["learned_expected"]["utility"]),
        ("Joint vs frozen encoder\n(both dynamic)", lambda r: r["joint"]["learned_expected"]["utility"] -
         r["joint_frozen_encoder"]["learned_expected"]["utility"]),
        ("Joint dynamic vs\nits selected static", lambda r: r["joint"]["difference"]["utility"]),
    )
    for i, (label, function) in enumerate(contrasts):
        values = [function(result["runs"][seed]) for seed in SEEDS]
        axes[1].bar(i, np.mean(values), width=0.58, color="#c4dce2" if i < 2 else "#edc4be")
        for j, value in enumerate(values):
            axes[1].scatter(i + (j - 1) * 0.1, value, color=COLORS[j], s=38, zorder=3,
                            label=f"Seed {SEEDS[j]}" if i == 0 else None)
        axes[1].text(i, np.mean(values) + (0.002 if i < 2 else -0.003), f"{np.mean(values):+.5f}",
                     ha="center", va="bottom" if i < 2 else "top", fontweight="bold")
    axes[1].axhline(0, color="#687585", lw=1)
    axes[1].set_xticks(range(3), [item[0] for item in contrasts])
    axes[1].set_ylabel("Paired expected-utility difference")
    axes[1].set_title("B  Training benefit and allocation cost", loc="left", fontweight="bold")
    axes[1].grid(axis="y", alpha=0.18)
    axes[1].set_ylim(-0.027, 0.033)
    axes[1].legend(frameon=False, loc="upper right", fontsize=8)
    fig.suptitle("Fixed digits experiment: joint training improves J; dynamic allocation loses to static T",
                 fontsize=13, fontweight="bold", y=1.01)
    fig.text(0.5, -0.015, "360 test images reused across three seeds. Dots are individual seeds; bars are descriptive means, not confidence intervals.\n"
             "J = E[correct text × (1 − weighted pixel error) − 0.05 × linear MACs / 10000]. Static choice was frozen on validation.",
             ha="center", fontsize=9)
    fig.tight_layout()
    for extension in ("png", "svg", "pdf"):
        fig.savefig(args.output_dir / f"joint_control_results.{extension}", dpi=200, bbox_inches="tight")
    plt.close(fig)

    with np.load(root / "data/test_inputs.npz", allow_pickle=False) as data:
        inputs, ids = data["x"], data["id"]
    with np.load(root / "data/test_targets.npz", allow_pickle=False) as data:
        targets, labels = data["target"], data["label"]
        if not np.array_equal(ids, data["id"]):
            raise ValueError("input/target order mismatch")
    sample_paths = [root / "run/exports/test/1103" / arm / "sampled_outputs.npz" for arm in ARMS]
    samples = []
    for path in sample_paths:
        with np.load(path, allow_pickle=False) as data:
            if not np.array_equal(ids, data["id"]):
                raise ValueError("sample input order mismatch")
            samples.append({name: data[name].copy() for name in data.files})
    columns = 12
    fig, axes = plt.subplots(6, columns, figsize=(15, 7.5))
    row_names = ("Observed input", "Clean target", *LABELS)
    for column in range(columns):
        images = [inputs[column, :64], targets[column]]
        images.extend(sample["greedy_actor_image_uint8"][column] / 255.0 for sample in samples)
        for row, pixels in enumerate(images):
            axes[row, column].imshow(pixels.reshape(8, 8), cmap="gray", vmin=0, vmax=1,
                                      interpolation="nearest")
            axes[row, column].set_xticks([])
            axes[row, column].set_yticks([])
            for spine in axes[row, column].spines.values():
                spine.set_visible(False)
            if column == 0:
                axes[row, column].set_ylabel(row_names[row], rotation=0, ha="right", va="center", labelpad=7)
            if row == 0:
                axes[row, column].set_title(f"id {int(ids[column])}\nlabel {int(labels[column])}", fontsize=8)
            if row >= 2:
                token = int(samples[row - 2]["greedy_actor_token"][column])
                axes[row, column].set_xlabel(f"token {token}", fontsize=8,
                                              color="#24765c" if token == labels[column] else "#b23a37")
    fig.suptitle("Actual generated pixels and text tokens | seed 1103 | first 12 test IDs in saved order",
                 fontsize=13, fontweight="bold")
    fig.text(0.5, 0.01, "Unfiltered examples. Greedy actor, stochastic text; all observed greedy routes were T → STOP.\n"
             "Primary metrics average the full stochastic finite law. Native HIA reproduced these saved greedy outputs byte for byte.",
             ha="center", fontsize=9)
    fig.subplots_adjust(left=0.14, right=0.99, top=0.88, bottom=0.11, hspace=0.35, wspace=0.15)
    for extension in ("png", "pdf"):
        fig.savefig(args.output_dir / f"actual_outputs.{extension}", dpi=200, bbox_inches="tight")
    plt.close(fig)
    records = {"schema": "hepta.ndu.joint-digits.figures.v1",
               "source_sha256": sha(Path(__file__)), "summary_sha256": sha(summary_path),
               "sample_selection": "first 12 saved test IDs, seed 1103, all four arms; no score filtering",
               "selected_ids": ids[:columns].tolist(),
               "inputs_sha256": sha(root / "data/test_inputs.npz"),
               "targets_sha256": sha(root / "data/test_targets.npz"),
               "samples_sha256": {arm: sha(path) for arm, path in zip(ARMS, sample_paths)},
               "files": {path.name: sha(path) for path in sorted(args.output_dir.iterdir()) if path.is_file()}}
    (args.output_dir / "figure_manifest.json").write_text(json.dumps(records, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"figures": list(records["files"]), "selected_ids": records["selected_ids"]}))


if __name__ == "__main__":
    main()
