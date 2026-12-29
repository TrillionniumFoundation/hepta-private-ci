"""Plot native parameter trajectories and separately labelled reference loss."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--campaign", type=Path, required=True)
p.add_argument("--audit", type=Path, required=True)
p.add_argument("--output-stem", type=Path, required=True)
a = p.parse_args()
raw = a.campaign.read_bytes()
r, audit = json.loads(raw), json.loads(a.audit.read_text())
assert audit["passed"] and audit["campaign_sha256"] == hashlib.sha256(raw).hexdigest()
names = ["frozen", "raw_error_broadcast", "common_direction", "vector", "diagonal_trace"]
labels = ["Frozen", "Raw-error broadcast", "Common direction", "Full vector", "Diagonal trace"]
colors = ["#7B8794", "#C44937", "#8B6F47", "#2457A7", "#168877"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "text.color": "#233044"})
fig, ax = plt.subplots(1, 2, figsize=(13.2, 5.8), gridspec_kw={"width_ratios": [1.2, 1]})
for name, label, color in zip(names, labels, colors):
    h = r["runs"][0]["arms"][name]["history"]
    weights = np.array([[0, 0]] + [v["b_after_q16"] for v in h]) / 65536
    error = np.linalg.norm(weights - np.array([3/8, -1/4]), axis=1)
    ax[0].semilogy(np.arange(len(error)), error, label=label, color=color, lw=2.2)
ax[0].set(title="A  Native parameter trajectories", xlabel="Batch update", ylabel="Distance from the known teacher")
ax[0].grid(alpha=0.14)
ax[0].legend(frameon=False, fontsize=10, loc="lower left")
loss = [audit["summaries"][n]["exact_real_relaxation_heldout_loss_float"] for n in names]
ax[1].barh(labels, loss, color=colors, height=0.55)
ax[1].invert_yaxis()
ax[1].set_xscale("log")
ax[1].set(title="B  Heldout real-relaxation reference", xlabel="Half mean squared error at native returned weights", xlim=(1e-7, 1))
ax[1].grid(axis="x", alpha=0.14)
for i, v in enumerate(loss): ax[1].text(v*1.18, i, f"{v:.3g}", va="center", fontsize=10)
fig.suptitle("HIA temporal credit: complete native learning path", x=0.06, y=0.98, ha="left", fontsize=18, fontweight="bold")
fig.text(0.06, 0.91, "Two states / two parameters  |  12 train + 12 heldout sequences  |  64 updates  |  Colab CPU", fontsize=11)
fig.text(0.06, 0.03, "Matched rows and update opportunities; actual work differs. Seven timing replays are not independent task samples.\nPanel B is an exact-real reference. Native Q16 loss rounds to zero for the vector and diagonal arms.", fontsize=9, color="#526173")
fig.tight_layout(rect=(0.03, 0.11, 0.99, 0.88), w_pad=3)
a.output_stem.parent.mkdir(parents=True, exist_ok=True)
for ext in ("png", "pdf"): fig.savefig(a.output_stem.with_suffix("."+ext), dpi=200, bbox_inches="tight")
plt.close(fig)
