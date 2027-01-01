"""Render the already recorded native88 metrics; does not load a model or NPZ."""
from pathlib import Path
import json
import hashlib
from fractions import Fraction
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
data_path = ROOT / "RECORDED_PLOT_DATA_V1.json"
data = json.loads(data_path.read_text())
def exact(v):
    return float(Fraction(int(v["numerator"]), int(v["denominator"])))

teacher = np.array([exact(r["margin_exact"]) for r in data["teacher"]])
groups = {
    g: np.array([exact(r["max_abs_difference_exact"])
                 for r in data["protection"] if r["group"] == g])
    for g in ("old32", "exposed32")
}
assert teacher.shape == (12,)
assert all(v.shape == (32,) for v in groups.values())
assert np.all(np.isfinite(teacher))
assert all(np.all(np.isfinite(v)) and np.all(v >= 0) for v in groups.values())
threshold = exact(data["thresholds"]["protection"])
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titleweight": "bold", "axes.titlelocation": "left",
    "savefig.facecolor": "#ffffff", "figure.facecolor": "#ffffff",
    "axes.labelcolor": "#24334a", "text.color": "#17263a",
    "xtick.color": "#46576b", "ytick.color": "#46576b",
    "svg.hashsalt": "pft-native88-recorded-v1",
})
fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.0))
fig.subplots_adjust(left=0.07, right=0.98, top=0.77, bottom=0.22, wspace=0.28)
fig.text(0.07, 0.935, "Joint76: native model validation", fontsize=19, weight="bold")
fig.text(0.07, 0.875,
         "88 forward calls  |  680 input positions  |  4 original gates passed  |  parent restored",
         fontsize=10.5, color="#46576b")

ax = axes[0]
x = np.arange(1, 13)
ax.bar(x, (teacher - 1.0) * 1e6, color="#197b8d", width=0.72)
ax.axhline(0, color="#a8463f", linewidth=1.2, linestyle="--")
ax.set_ylim(-7, max(240.0, float(max((teacher - 1.0) * 1e6)) * 1.13))
ax.set_xlim(0.3, 12.7)
ax.set_xticks(x)
ax.set_xlabel("Teacher prefix")
ax.set_ylabel("Margin above the original gate of 1 (×10⁻⁶)")
ax.set_title("12 / 12 teacher margins pass", pad=12)
ax.grid(axis="y", alpha=0.16)
ax.set_axisbelow(True)
ax.text(0.03, 0.95, "Minimum margin: 1.0001974106", transform=ax.transAxes,
        va="top", fontsize=10, bbox=dict(facecolor="white", edgecolor="none", alpha=0.9))

ax = axes[1]
floor = 1e-8
for g, label, color, marker in [
        ("old32", "Original development protection", "#365ca5", "o"),
        ("exposed32", "Exposed development protection", "#dc923b", "s")]:
    ax.scatter(np.arange(1, 33), np.maximum(groups[g], floor), s=27,
               marker=marker, label=label, color=color, alpha=0.84, linewidths=0.3)
ax.axhline(threshold, color="#a8463f", linewidth=1.3, linestyle="--",
           label="Original limit: 2×10⁻⁴")
ax.set_yscale("log")
positive = [float(v) for a in groups.values() for v in a if v > 0]
ax.set_ylim(min(1e-7, min(positive) / 2) if positive else floor, 4e-4)
ax.set_xlim(0, 33)
ax.set_xlabel("Protection input within each group")
ax.set_ylabel("Maximum absolute edited-logit change")
ax.set_title("64 / 64 protection inputs pass", pad=12)
ax.grid(axis="y", which="major", alpha=0.16)
ax.set_axisbelow(True)
ax.legend(loc="lower left", frameon=False, fontsize=8.5)
ax.text(0.03, 0.92, "Maximum in each group: 4.2915×10⁻⁶",
        transform=ax.transAxes, va="top", fontsize=9.5,
        bbox=dict(facecolor="white", edgecolor="none", alpha=0.9))

fig.text(0.07, 0.09,
         "These are finite development inputs already used in construction. No fresh-holdout claim.",
         fontsize=9.5, color="#46576b")
fig.text(0.07, 0.048,
         "Source: native88 recorded exact metrics · science SHA256 9668fdf1…a5a11a0f0 · commit 69d809d",
         fontsize=8.5, color="#657489")
png = ROOT / "Native88_Recorded_Results_V1.png"
svg = ROOT / "Native88_Recorded_Results_V1.svg"
fig.savefig(png, dpi=200)
fig.savefig(svg, metadata={"Date": None})
plt.close(fig)
files = []
for p in [data_path, Path(__file__).resolve(), png, svg]:
    b = p.read_bytes()
    files.append({"path": p.name, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()})
manifest = {
    "schema": "pft.native88.recorded-figure.v1",
    "source_result_sha256": data["source_raw_sha256"],
    "scientific_calls": 0,
    "npz_decodes": 0,
    "operation": "Exact recorded rational metrics converted only for descriptive plotting.",
    "files": files,
}
(ROOT / "FIGURE_MANIFEST_V1.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, indent=2))

