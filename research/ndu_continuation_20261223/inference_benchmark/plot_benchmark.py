"""Plot the independently checked same-process inference benchmark."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot(evidence, output):
    output.mkdir(parents=True, exist_ok=False)
    raw = (evidence/"results.json").read_bytes()
    checked_raw = (evidence/"independent_audit/summary.json").read_bytes()
    data, checked = json.loads(raw), json.loads(checked_raw)
    if not checked["passed"] or not all(data["semantic_gates"].values()):
        raise ValueError("The identity gates and independent audit must pass")
    arms = data["arms"]
    labels = ["Raw JSON policy", "Prepared arrays + old checks", "Prepared NumPy", "Prepared HIA", "Static T"]
    means = np.array([data["timings"][arm]["mean_rollout_seconds"]*1000 for arm in arms])
    colors = ["#7e8993", "#a9bac8", "#2669a8", "#d68237", "#32836a"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.7), gridspec_kw={"width_ratios": [1.1, 1]})
    left, right = axes
    positions = np.arange(5)
    left.barh(positions, means, color=colors, height=.64)
    left.set_yticks(positions, labels)
    left.invert_yaxis()
    left.set_xlim(0, max(means)*1.2)
    left.set_xlabel("Mean complete generation time (ms)")
    left.set_title("Same process, all five implementations", loc="left", fontweight="bold")
    for y, value in zip(positions, means):
        left.text(value+.025, y, f"{value:.6f}", va="center", fontsize=9)
    extra = 100*np.array([means[3]/means[2]-1, means[2]/means[4]-1, means[3]/means[4]-1])
    compare = ["HIA vs prepared NumPy", "Prepared NumPy vs static T", "HIA vs static T"]
    right.barh(np.arange(3), extra, color=[colors[3], colors[2], colors[3]], height=.55)
    right.set_yticks(np.arange(3), compare)
    right.invert_yaxis()
    right.set_xlim(0, max(extra)*1.25)
    right.set_xlabel("Additional runtime relative to comparator (%)")
    right.set_title("Remaining overhead is retained", loc="left", fontweight="bold")
    for y, value in enumerate(extra):
        right.text(value+.2, y, f"+{value:.2f}%", va="center")
    for axis in axes:
        axis.set_axisbelow(True)
        axis.grid(axis="x", color="#e7ebef", linewidth=.8)
    fig.suptitle(f"Preparation speeds up the raw dynamic implementation {means[0]/means[2]:.2f}x",
                 x=.02, ha="left", fontsize=15, fontweight="bold")
    fig.text(.02, .045, "172,035 timed paths: 3 fixed generators × 3,823 inputs × 5 arms × 3 timing rounds.\n"
             "All prepared dynamic outputs are byte-identical to raw. Repeated streams are not new independent trials.",
             fontsize=9, color="#394957")
    fig.subplots_adjust(left=.20, right=.97, top=.80, bottom=.24, wspace=.85)
    for extension in ("png", "svg"):
        fig.savefig(output/("inference_benchmark."+extension), dpi=180, facecolor="white")
    vector = output/"inference_benchmark.svg"
    vector.write_text("\n".join(line.rstrip() for line in vector.read_text().splitlines())+"\n")
    plt.close(fig)
    sha = lambda value: hashlib.sha256(value).hexdigest()
    manifest = dict(source_sha256=sha(Path(__file__).read_bytes()),
        results_sha256=sha(raw), independent_audit_sha256=sha(checked_raw),
        archive_sha256=checked["archive_sha256"], no_new_timing_or_statistical_interval=True,
        figures={p.name: dict(bytes=p.stat().st_size, sha256=sha(p.read_bytes()))
                 for p in sorted(output.iterdir())})
    (output/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(plot(args.evidence, args.output), indent=2))
