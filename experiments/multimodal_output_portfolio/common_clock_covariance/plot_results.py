"""Plot retained observations without rerunning the experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--result", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
a = p.parse_args()
assert hashlib.sha256(a.result.read_bytes()).hexdigest() == "5be658f6f066397b38b5002484bf758b8247482df89042987621cefa40ae5851"
d = json.loads(a.result.read_text())
assert d["schema"] == "hepta.ndu-common-clock-diagnostic.v1"
assert d["source_sha256"] == "896df468af140f2b319a0986246c1c7658ea49c9e99b4aa02144411d3366f01e"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#BCC5CF", "text.color": "#25334A",
                     "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 2, figsize=(12, 5.4))
w = np.linspace(0, 1, 501)
styles = {"simultaneous": ("#1768AC", "Simultaneous exposure", "o"),
          "switching": ("#CF7526", "Time-averaged switching", "s")}
for model, (color, label, marker) in styles.items():
    v = 0.04*w + 0.09*(1-w)
    v += (2*w-1)**2 if model == "simultaneous" else 1
    ce = 0.18 + 0.11*w - 0.15*(w-0.5)**2 - v/2
    axes[0].plot(w, ce, color=color, lw=2.5, label=label)
    opt = d["constant_control_optimization"][model]
    x, y = opt["optimal_weight"], opt["optimal_certainty_equivalent"]
    axes[0].scatter([x], [y], color=color, marker="*", s=160, zorder=5)
    axes[0].annotate(f"w* = {x:.4f}", (x, y), xytext=(-65, 15),
                     textcoords="offset points", color=color)
    axes[1].plot(w, v, color=color, lw=2)
    rows = d["calibration"][model]["samples"]
    x = np.array([r["weight"] for r in rows])
    y = np.array([r["estimated_covariance_rate"] for r in rows])
    ci = np.array([r["joint_confidence_interval"] for r in rows])
    axes[1].errorbar(x, y, yerr=np.vstack((y-ci[:, 0], ci[:, 1]-y)),
                     fmt=marker, color=color, capsize=4, ms=6, lw=1.5, label=label)
for ax in axes:
    ax.set_xlabel("Allocation to channel 1, w")
    ax.set_xlim(-0.035, 1.035)
    ax.grid(axis="y", color="#E5EAF0", lw=0.8)
    ax.set_axisbelow(True)
axes[0].set_title("A. Clock law changes the optimum", loc="left", pad=14)
axes[0].set_ylabel("Certainty equivalent, including registered costs")
axes[0].legend(loc="lower center", frameon=False, fontsize=9)
axes[1].set_title("B. Endpoints do not identify the mixed law", loc="left", pad=14)
axes[1].set_ylabel("Conditional covariance rate")
axes[1].set_ylim(-0.055, 1.22)
axes[1].legend(loc="lower right", frameon=False, fontsize=9)
fig.suptitle("Identical endpoint laws, different output-portfolio decisions",
             x=0.065, y=0.99, ha="left", fontsize=16, weight="bold")
fig.text(0.065, 0.925, "Fixed Gaussian diagnostic: exact curves and retained Colab observations",
         fontsize=10, color="#526273")
fig.text(0.065, 0.03, "393,216 increments | six frozen conditions | 99% joint variance intervals\n"
         "Declared stochastic models; this figure does not measure natural-media quality.",
         fontsize=9, color="#526273", linespacing=1.5)
fig.subplots_adjust(left=0.07, right=0.985, bottom=0.20, top=0.81, wspace=0.28)
a.output.parent.mkdir(parents=True, exist_ok=True)
for ext in ("png", "svg"):
    fig.savefig(a.output.with_suffix("." + ext), dpi=220, facecolor="white")
