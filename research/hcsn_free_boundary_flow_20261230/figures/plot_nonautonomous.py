"""Render only saved affine-drift results; never import or run a solver."""

import gzip
import hashlib
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "cloud/colab_nonautonomous/nonautonomous.json.gz"
EXPECTED_RAW = "1f49b68f2f1543244b6a9939780f22ec846f9b8f878483021d27612b36314519"
raw = gzip.decompress(SOURCE.read_bytes())
assert hashlib.sha256(raw).hexdigest() == EXPECTED_RAW
data = json.loads(raw)
assert data["all_passed"] and data["checks"] == 779

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10,
    "axes.titlesize": 12, "axes.labelsize": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": "#f7f9fc", "axes.facecolor": "white",
    "grid.alpha": 0.22, "axes.titlepad": 13,
})
fig, axes = plt.subplots(2, 2, figsize=(12.8, 9.4))
fig.subplots_adjust(left=0.08, right=0.97, bottom=0.15, top=0.86,
                    wspace=0.29, hspace=0.39)
fig.suptitle("Affine-drift renewal: one frozen Colab run", x=0.08, ha="left",
             y=0.965, fontsize=21, fontweight="bold", color="#162c46")
fig.text(0.08, 0.916,
         "20 cases  ·  779 checks passed  ·  60 backward calls  ·  fixed T = 2, refractory r = 0.25",
         color="#52657d", fontsize=11)

families = ("neutral", "constant_negative", "ramp_up", "ramp_down")
colors = dict(zip(families, ("#2563a6", "#19847b", "#ca752c", "#7958a6")))
labels = {"neutral": "Zero drift", "constant_negative": "Constant drift -0.25",
          "ramp_up": "Drift -0.125 to +0.125", "ramp_down": "Drift +0.125 to -0.125"}
ax = axes[0, 0]
for family in families:
    row = next(x for x in data["cases"] if x["family"] == family and x["N"] == 256)
    ax.plot(row["trajectories"]["t"], row["trajectories"]["torch_J"],
            color=colors[family], linewidth=2, label=labels[family])
ax.set(title="A  Boundary flow retains calendar history", xlabel="Calendar time t",
       ylabel="Expected event flow J(t)")
ax.legend(frameon=False, fontsize=8.3, loc="upper right")
ax.grid(True)

constant = [x for x in data["grid_diagnostics"] if x["constant_drift"]]
for ax, field, title, ylabel in (
    (axes[0, 1], "continuous_absolute_errors", "B  Count error against continuous formula", "Absolute error in M"),
    (axes[1, 0], "continuous_x_sigma_a_gradient_max_errors", "C  Continuous gradient error remains finite", "Maximum absolute error in dM/d(x, sigma, a)"),
):
    for row in constant:
        y = row["readouts"]["M"][field]
        ax.loglog(row["N"], y, "o-", color=colors[row["family"]], linewidth=2,
                  markersize=5, label=labels[row["family"]])
    y_end = constant[0]["readouts"]["M"][field][-1]
    ax.loglog([64, 128, 256], [4*y_end, 2*y_end, y_end], "--",
              linewidth=1.1, color="#8a98aa", label="Scaled 1/N guide")
    ax.set(title=title, xlabel="Number of time cells N", ylabel=ylabel)
    ax.set_xticks([32, 64, 128, 256], ["32", "64", "128", "256"])
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(True, which="both")

ax = axes[1, 1]
timing_rows = []
for N in (32, 64, 128, 256):
    rows = [x for x in data["cases"] if x["grid_family"] and x["N"] == N]
    timing_rows.append({
        "N": N,
        "forward_ms": 1000*statistics.median(x["phase_cost"]["torch_forward"]["wall_seconds"] for x in rows),
        "three_backward_ms": 1000*statistics.median(sum(x["phase_cost"][k+"_backward"]["wall_seconds"] for k in ("M", "JT", "F1")) for x in rows),
        "reference_ms": 1000*statistics.median(x["phase_cost"]["analytic_reference"]["wall_seconds"] for x in rows),
    })
for offset, field, color, label in (
    (-0.24, "forward_ms", "#2563a6", "Torch forward"),
    (0.0, "three_backward_ms", "#ca752c", "Three readout backward calls"),
    (0.24, "reference_ms", "#7c8a9b", "Independent analytic reference"),
):
    ax.bar([i+offset for i in range(4)], [x[field] for x in timing_rows],
           width=0.22, color=color, label=label)
ax.set_xticks(range(4), [str(x["N"]) for x in timing_rows])
ax.set(title="D  Recorded phase costs, four-family medians", xlabel="Number of time cells N",
       ylabel="Wall time per case (milliseconds)")
ax.legend(frameon=False, fontsize=8.0, loc="upper left")
ax.grid(True, axis="y")
ax.set_axisbelow(True)

fig.text(0.08, 0.054,
         "Saved-data visualization; no solver rerun. Coarse-grid errors need not decrease monotonically.\n"
         "Discrete implementation agreement (~1e-15) is distinct from continuous error. Phase costs are different workloads.",
         fontsize=9, color="#52657d", linespacing=1.5)
target = HERE / "nonautonomous.png"
fig.savefig(target, dpi=160)
plt.close(fig)
manifest = {
    "schema": "hepta.hcsn.nonautonomous-figure.v1",
    "source": str(SOURCE.relative_to(HERE.parent)),
    "compressed_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "raw_sha256": EXPECTED_RAW,
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "figure": target.name, "bytes": target.stat().st_size,
    "figure_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    "timing_rows": timing_rows,
    "scientific_model_executions": 0,
    "scope": "Render retained trajectories, constant-drift errors and recorded phase times only.",
}
(HERE / "nonautonomous_manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
print(json.dumps({"figure": target.name, "bytes": manifest["bytes"],
                  "sha256": manifest["figure_sha256"], "scientific_runs": 0}))
