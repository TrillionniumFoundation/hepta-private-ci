"""Visualize retained arrays only; never rerun a scientific model."""

import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
summary = json.loads((ROOT / "results/run_v1/summary.json").read_text())
raw = ROOT / "results/run_v1/arrays.npz"
if hashlib.sha256(raw.read_bytes()).hexdigest() != summary["raw_arrays"]["sha256"]:
    raise ValueError("saved raw array identity mismatch")
rows = []
with np.load(raw, allow_pickle=False) as arrays:
    for record in summary["records"]:
        if record["kind"] != "grid":
            continue
        prefix = record["prefix"]
        row = {"drift": record["parameters"][2], "steps": record["steps"]}
        for name in ["flux", "count", "flux_gradient", "count_gradient"]:
            errors = np.max(np.abs(arrays[prefix + "_" + name]
                                    - arrays[prefix + "_reference_" + name]), axis=0)
            if np.ndim(errors) == 0:
                row[name] = float(errors)
            else:
                for coordinate, value in zip(summary["tangent_order"], errors):
                    row[name + "_" + coordinate] = float(value)
        rows.append(row)
with (ROOT / "grid_metrics.csv").open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "svg.fonttype": "none", "savefig.facecolor": "white"})
fig, axes = plt.subplots(2, 2, figsize=(12.4, 8.1), constrained_layout=True)
drift_colors = ["#2563a6", "#8855a6", "#d17a22"]
for axis, name, title in zip(axes[0], ["flux", "count"],
                             ["A  Intensity: faster than the conservative second-order bound",
                              "B  Count: second-order time integration"]):
    for drift, color in zip(sorted({row["drift"] for row in rows}), drift_colors):
        selected = [row for row in rows if row["drift"] == drift]
        axis.plot([row["steps"] for row in selected], [row[name] for row in selected],
                  "o-", color=color, linewidth=1.8, markersize=4, label=f"drift = {drift:g}")
    axis.set_title(title, loc="left", fontsize=10.5, fontweight="bold")
    axis.set_ylabel("Maximum absolute error over all time nodes")
    axis.legend(frameon=False, fontsize=9)
coordinates = summary["tangent_order"]
colors = ["#2563a6", "#198267", "#d17a22", "#8855a6"]
steps = sorted({row["steps"] for row in rows})
for axis, name, title in zip(axes[1], ["flux_gradient", "count_gradient"],
                             ["C  Intensity sensitivities", "D  Count sensitivities"]):
    for coordinate, color in zip(coordinates, colors):
        errors = [max(row[name + "_" + coordinate] for row in rows if row["steps"] == n) for n in steps]
        axis.plot(steps, errors, "o-", linewidth=1.8, markersize=4, color=color,
                  label=coordinate.replace("_", " "))
    axis.set_title(title, loc="left", fontsize=10.5, fontweight="bold")
    axis.set_ylabel("Maximum absolute error over time and three drifts")
    axis.legend(frameon=False, fontsize=9)
for axis in axes.flat:
    axis.set_xscale("log", base=2)
    axis.set_yscale("log")
    axis.set_xticks(steps, labels=[str(n) for n in steps])
    axis.set_xlabel("Time steps N; fixed T = 1 and refractory r = 0.25")
    axis.grid(which="major", alpha=0.22, linewidth=0.7)
fig.suptitle("HCSN exact-space time qualification\nConstant coefficients; original integer-delay update; all saved grids retained",
             fontsize=14, fontweight="bold")
fig.savefig(ROOT / "continuum_time.png", dpi=180)
fig.savefig(ROOT / "continuum_time.svg")
plt.close(fig)
print(json.dumps({"source_summary_sha256": hashlib.sha256((ROOT / "results/run_v1/summary.json").read_bytes()).hexdigest(),
                  "saved_grid_records": len(rows), "outputs": ["grid_metrics.csv", "continuum_time.png", "continuum_time.svg"]}))
