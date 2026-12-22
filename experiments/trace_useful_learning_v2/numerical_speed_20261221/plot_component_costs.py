"""Render saved CPU observations. No solver, model or network calls."""
from pathlib import Path
import json, os
ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "mplconfig"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
data = json.loads((ROOT / "COST_SOURCE.json").read_text())
assert data["new_models"] == data["new_solvers"] == 0
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "svg.hashsalt": "hepta-numerical-cost-v1", "savefig.facecolor": "#f7f9fc"})
fig, axes = plt.subplots(1, 2, figsize=(14.6, 6.3))
fig.set_facecolor("#f7f9fc")
for ax in axes:
    ax.set_facecolor("#f7f9fc")
    ax.set_axisbelow(True)
    ax.grid(axis="x" if ax is axes[0] else "y", color="#dfe5ec", linewidth=.7)
a = axes[0]
labels = ["QR coefficients", "Exact moment verification", "Native CE: 96 forwards + output", "CE saved-output checks"]
values = np.array([data["qr"]["core_cpu_seconds"], data["qr"]["exact_verification_cpu_seconds"],
    data["native_ce"]["child_cpu_seconds"], data["native_ce"]["readback_cpu_seconds"]]) * 1000
a.barh(np.arange(4), values, color=["#168c89", "#db8a37", "#526f9a", "#97aac4"], height=.58)
a.set_yticks(np.arange(4), labels)
a.invert_yaxis()
for i, v in enumerate(values):
    a.text(v+6, i, f"{v:.3f} ms", va="center", color="#203145")
a.set_xlim(0, 510)
a.set_xlabel("Recorded CPU time (ms)")
a.set_title("A  Fixed P15: measured component costs", loc="left", weight="bold", fontsize=12, pad=19)
a.text(0, -.21, "Two separate events. Target creation, compilation and some control\ncosts are outside these bars; these are not total training times.",
    transform=a.transAxes, va="top", fontsize=9.4, color="#526171", linespacing=1.5)
b = axes[1]
cases = data["identical_feature"]["cases"]
x = np.arange(4)
series = [("Full factor from moments", "rebuild_cpu_s", "#8b9bb1"),
    ("8-row Woodbury", "woodbury_cpu_s", "#cc8b41"),
    ("8 sequential updates", "sequential_cpu_s", "#806898"),
    ("Identical-feature update", "identical_cpu_s", "#168c89")]
for k, (label, key, color) in enumerate(series):
    b.bar(x+(k-1.5)*.18, np.array([c[key] for c in cases])*1000,
          width=.17, label=label, color=color)
b.set_xticks(x, [f"Cell {c['cell']}" for c in cases])
b.set_ylim(0, 590)
b.set_ylabel("Recorded update-stage CPU time (ms)")
b.set_title("B  Exact online update of 8 shared-feature rows", loc="left", weight="bold", fontsize=12, pad=19)
b.legend(loc="upper center", bbox_to_anchor=(.5, 1.02), ncol=2, frameon=False, fontsize=8.7)
b.text(0, -.21, "Four different fixed problems in one event; no timing replicates.\nBase initialization and subsequent face solutions are excluded.",
    transform=b.transAxes, va="top", fontsize=9.4, color="#526171", linespacing=1.5)
fig.suptitle("Measured improvements, with verification costs retained", x=.03, ha="left",
    y=.985, fontsize=17, fontweight="bold", color="#203145")
fig.subplots_adjust(left=.23, right=.98, bottom=.25, top=.83, wspace=.42)
fig.savefig(ROOT / "NUMERICAL_COMPONENT_COSTS.png", dpi=160)
fig.savefig(ROOT / "NUMERICAL_COMPONENT_COSTS.svg", metadata={"Date": None})
plt.close(fig)
