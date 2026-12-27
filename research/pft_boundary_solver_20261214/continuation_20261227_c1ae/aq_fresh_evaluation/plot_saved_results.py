"""Render the frozen AQ evaluation; no model, sampling or metric recomputation."""

import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent
source = ROOT / "execution_v1" / "RESULTS.json"
raw = source.read_bytes()
expected = "6ab299243b900066b0d0328ce7a5d705fe06a2eeafe9e36118b589e949509ebd"
if hashlib.sha256(raw).hexdigest() != expected:
    raise ValueError("Saved scientific result differs from the frozen figure source")
record = json.loads(raw)
ae = record["native_metrics"]["euclidean"]
aq = record["native_metrics"]["weighted"]
if record["primary_success"] is not False:
    raise ValueError("Unexpected primary outcome")
if [row["task"] for row in ae["task_rows"]] != [row["task"] for row in aq["task_rows"]]:
    raise ValueError("Task order mismatch")

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11,
    "axes.spines.top": False, "axes.spines.right": False,
    "svg.hashsalt": "pft-aq-fixed-fresh8-20261227",
})
fig, ax = plt.subplots(figsize=(11.8, 5.6))
fig.subplots_adjust(left=0.095, right=0.975, bottom=0.24, top=0.78)
x = np.arange(8)
width = 0.34
ax.bar(x - width / 2, [row["delta_nll"] for row in ae["task_rows"]],
       width, label="AE: Euclidean edit", color="#356DAD", zorder=3)
ax.bar(x + width / 2, [row["delta_nll"] for row in aq["task_rows"]],
       width, label="AQ: covariance-weighted edit", color="#D58224", zorder=3)
ax.axhline(0, color="#243447", linewidth=1)
ax.set_xticks(x, [str(row["task"]) for row in ae["task_rows"]])
ax.set_xlabel("Frozen task identifier")
ax.set_ylabel("Change in NLL relative to parent (nats)")
ax.set_ylim(-0.006, 0.034)
ax.grid(axis="y", color="#E1E6EB", linewidth=0.8, zorder=0)
ax.legend(loc="upper left", frameon=False)
fig.text(0.095, 0.925, "NLL on eight fixed fresh tasks", fontsize=19, weight="bold")
fig.text(0.095, 0.865, "Positive values mean degradation relative to the parent model", fontsize=12)
fig.text(0.975, 0.925, "PRIMARY OUTCOME: FAIL", ha="right", fontsize=12, weight="bold", color="#9B3C27")
fig.text(0.095, 0.135,
         f"Mean change: AE {ae['mean_delta_nll']:+.6f}  |  AQ {aq['mean_delta_nll']:+.6f} nats.  "
         f"Worst-two mean: AE {ae['worst_quarter_delta_nll']:+.6f}  |  AQ {aq['worst_quarter_delta_nll']:+.6f}.",
         fontsize=10)
fig.text(0.095, 0.085, "One frozen run; two scored positions per task. Four of six original gates pass; both NLL gates fail.", fontsize=10)
fig.text(0.095, 0.040, "Source: execution_v1/RESULTS.json, SHA-256 6ab299243b900066...  |  Figure reads saved metrics only.", fontsize=9, color="#51606F")
out = ROOT / "figures"
out.mkdir(exist_ok=True)
fig.savefig(out / "AQ_Fresh_Tasks_20261227.png", dpi=180, facecolor="white")
fig.savefig(out / "AQ_Fresh_Tasks_20261227.svg", facecolor="white", metadata={"Date": None})
plt.close(fig)
manifest = {
    "schema": "pft.aq-saved-result-figure.v1",
    "scientific_result_sha256": expected,
    "scientific_result_commit": "fe10aff053aa0ed5852443a1d83872cd069ea27a",
    "new_model_calls": 0, "new_validation_reads": 0, "metric_recomputations": 0,
    "files": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
              for p in sorted(out.glob("AQ_Fresh_Tasks_20261227.*"))},
}
(out / "FIGURE_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
print(json.dumps(manifest, sort_keys=True))
