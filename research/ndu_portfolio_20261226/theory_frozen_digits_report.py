"""Create descriptive figures from completed frozen artifacts; never fit a model."""

import csv
import io
import json
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent / "frozen_digits_entropic"
RUN = ROOT / "run_01"
OUTPUT = ROOT / "analysis"
SEEDS = (1103, 2207, 3301)
DATASETS = ("historical_test360", "historical_confirmation3823")
STRATEGIES = ("static_STOP", "static_T", "static_TI", "static_I", "static_IT",
              "original_RN_deployed", "risk_deployed")
LABELS = ("STOP", "T", "TI", "I", "IT", "Original control", "New entropic control")
ROUTES = ("STOP", "T", "TI", "I", "IT")


def load_npz(source):
    with np.load(source, allow_pickle=False) as content:
        return {name: content[name] for name in content.files}


def metrics_and_tradeoff():
    rows = []
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for axis, dataset in zip(axes, DATASETS):
        report = json.loads((RUN / (dataset + "_summary.json")).read_text())
        for strategy, label in zip(STRATEGIES, LABELS):
            values = []
            for seed in SEEDS:
                metric = report["seeds"][str(seed)]["exact"][strategy]
                row = {"population": dataset, "checkpoint_seed": seed, "strategy": strategy,
                       **{key: value for key, value in metric.items() if key != "route_mass"},
                       **{"route_probability_" + (route or "STOP"): mass for route, mass in metric["route_mass"].items()}}
                rows.append(row)
                values.append(metric)
            macs = np.mean([value["mean_macs"] for value in values])
            ce = np.mean([value["global_ce"] for value in values])
            color = "#b8482d" if strategy == "risk_deployed" else "#1e719d" if strategy == "original_RN_deployed" else "#636b73"
            axis.scatter([macs], [ce], color=color, s=55, zorder=3)
            offset = (8, 9) if strategy == "risk_deployed" else (-15, 25) if strategy == "original_RN_deployed" else (5, -13)
            if strategy == "static_T":
                offset = (-3, -25)
            elif strategy == "static_TI":
                offset = (5, 9)
            axis.annotate(label, (macs, ce), xytext=offset, textcoords="offset points", fontsize=8, color=color)
        axis.set_title("Historical 360 rows" if "test360" in dataset else "Historical 3,823 rows")
        axis.set_xlabel("Expected dense-linear MACs per input")
        axis.grid(alpha=0.2)
        axis.set_xlim(5100, 15100)
        axis.set_ylim(0.24, 0.405)
    axes[0].set_ylabel("Global entropic CE (eta = 2)")
    fig.suptitle("Same hard budget and fee; three fixed checkpoint means", fontsize=12)
    fig.tight_layout()
    fig.savefig(OUTPUT / "cost_and_global_ce.svg")
    fig.savefig(OUTPUT / "cost_and_global_ce.png", dpi=140)
    plt.close(fig)
    with (OUTPUT / "metrics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def actual_gallery():
    with zipfile.ZipFile(RUN / "RESTORED_INPUTS.zip") as archive:
        visible = load_npz(io.BytesIO(archive.read("old_bundle/data/test_inputs.npz")))
        targets = load_npz(io.BytesIO(archive.read("old_bundle/data/test_targets.npz")))
    actual = load_npz(RUN / "historical_test360_seed1103_actual.npz")
    if not np.array_equal(actual["id"], visible["id"]) or not np.array_equal(actual["id"], targets["id"]):
        raise AssertionError("Gallery identities do not align")
    indices = np.argsort(visible["id"])[:6]
    fig, axes = plt.subplots(len(indices), 5, figsize=(10, 12))
    columns = ((3, "Fixed T"), (2, "Original control"), (0, "New entropic control"))
    for row, index in enumerate(indices):
        images = [visible["x"][index, :64], targets["target"][index]]
        images += [actual["image"][strategy, index] for strategy, _ in columns]
        for column, pixels in enumerate(images):
            axes[row, column].imshow(pixels.reshape(8, 8), cmap="gray", vmin=0, vmax=1, interpolation="nearest")
            axes[row, column].set_xticks([])
            axes[row, column].set_yticks([])
        axes[row, 0].set_title("Observed input\nrow " + str(int(visible["id"][index])), fontsize=9)
        axes[row, 1].set_title("Reference only\ntrue token " + str(int(targets["label"][index])), fontsize=9)
        for column, (strategy, name) in enumerate(columns, start=2):
            token, route, macs = actual["token"][strategy, index], actual["route"][strategy, index], actual["macs"][strategy, index]
            axes[row, column].set_title(f"{name}: token {token}\n{ROUTES[route]}, {macs:,} MACs", fontsize=9)
    fig.suptitle("Actual sampled token + pixel outputs; checkpoint 1103\nFirst six original IDs, selected without outcome filtering; shared random streams", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(OUTPUT / "actual_outputs.png", dpi=140)
    plt.close(fig)
    (OUTPUT / "gallery_selection.json").write_text(json.dumps({
        "population": "historical_test360", "checkpoint_seed": 1103,
        "rule": "First six sorted original IDs; no outcome filtering",
        "ids": [int(visible["id"][index]) for index in indices],
        "reference_targets": "Shown only for offline explanation, never policy features",
        "actual_source": "run_01/historical_test360_seed1103_actual.npz"}, indent=2) + "\n")


def main():
    if not json.loads((RUN / "EXECUTION.json").read_text())["complete"]:
        raise ValueError("The scientific run is incomplete")
    OUTPUT.mkdir(exist_ok=True)
    metrics_and_tradeoff()
    actual_gallery()
    print(json.dumps({"files": [path.name for path in sorted(OUTPUT.iterdir())]}))


if __name__ == "__main__":
    main()
