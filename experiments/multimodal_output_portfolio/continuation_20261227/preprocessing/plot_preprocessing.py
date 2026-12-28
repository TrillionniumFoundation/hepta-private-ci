"""Plot only aggregate descriptors from the frozen preprocessing audit."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main(args):
    raw = args.audit.read_bytes()
    data = json.loads(raw)
    if not (data["original_corruption_replays_bitwise"]
            and data["mnist_independent_area_and_corruption_replay_bitwise"]):
        raise ValueError("The source preprocessing identities did not pass")
    names = ["original_training", "frozen_mnist_evaluation"]
    labels = ["Original\ntraining\n(n = 1,078)", "MNIST\nevaluation\n(n = 10,000)"]
    colors = ["#225ea8", "#d27632"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none"})
    figure = plt.figure(figsize=(13.0, 7.7))
    grid = figure.add_gridspec(2, 10,
                              left=.14, right=.975, top=.82, bottom=.46,
                              hspace=.38, wspace=.20)
    bottom = figure.add_gridspec(1, 3, left=.10, right=.975,
                                top=.345, bottom=.15, wspace=.32)
    for row, (name, label) in enumerate(zip(names, labels)):
        for digit in range(10):
            axis = figure.add_subplot(grid[row, digit])
            values = np.asarray(data[name]["mean_target_image_by_label"][str(digit)])
            if values.size != 64:
                raise ValueError("Expected an aggregate 8 by 8 mean image")
            axis.imshow(values.reshape(8, 8), cmap="gray_r", vmin=0, vmax=1,
                        interpolation="nearest")
            axis.set_xticks([])
            axis.set_yticks([])
            for spine in axis.spines.values():
                spine.set_visible(False)
            if row == 0:
                axis.set_title(str(digit), color="#4a5661", fontsize=10)
            if digit == 0:
                axis.set_ylabel(label, fontsize=9, labelpad=11,
                                rotation=0, ha="right", va="center")
    descriptors = [
        ("Target gray-level mean", "target_mean", None, (0, .36)),
        ("Median ink mass", "ink_mass_quantiles", 2, (0, 24)),
        ("Median RMS ink radius (pixels)", "rms_ink_radius_quantiles", 2, (0, 3.1)),
    ]
    for col, (title, key, index, limits) in enumerate(descriptors):
        axis = figure.add_subplot(bottom[0, col])
        values = [data[name][key] if index is None else data[name][key][index]
                  for name in names]
        axis.bar([0, 1], values, color=colors, width=.56)
        axis.set_xticks([0, 1], ["Training", "Evaluation"])
        axis.set_title(title, fontsize=10, pad=12)
        axis.set_ylim(*limits)
        axis.grid(axis="y", color="#e0e5e9", linewidth=.6)
        axis.set_axisbelow(True)
        for x, value in enumerate(values):
            axis.text(x, value + limits[1] * .025, f"{value:.3f}",
                      ha="center", fontsize=10)
    figure.suptitle("Input audit: consistent layout, different image distributions",
                   x=.065, ha="left", y=.967, fontsize=16, fontweight="bold")
    figure.text(.065, .91,
                "Class mean images use the same grayscale limits. Both input vectors contain 64 corrupted pixels + 64 visibility bits.",
                color="#4f5964", fontsize=10)
    figure.text(.065, .075,
                "Post-evaluation description of fixed datasets. No resizing, candidate, reward, or frozen comparison was changed.",
                color="#4f5964", fontsize=10)
    figure.text(.065, .039,
                "These distribution differences do not identify the causal contribution to low accuracy. Image panels contain class means only.",
                color="#4f5964", fontsize=9)
    args.output.mkdir(parents=True, exist_ok=True)
    for extension in ["png", "pdf", "svg"]:
        figure.savefig(args.output / ("Preprocessing_Distribution_Audit_20261227." + extension),
                       dpi=180, facecolor="white")
    plt.close(figure)
    record = {"schema": "hepta.ndu.preprocessing-figure.v1",
              "audit_sha256": hashlib.sha256(raw).hexdigest(),
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "scope": "Fixed descriptive dataset aggregates, not a causal or population estimate"}
    (args.output / "PREPROCESSING_FIGURE_SOURCES.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
