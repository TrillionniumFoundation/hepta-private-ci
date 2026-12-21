#!/usr/bin/env python3
"""Render previously recorded results; performs no model or solver operations."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT / "INPUTS.json").read_text())
arms = data["arms"]
assert [r["kappa"] for r in arms] == [0, .1, 1, 10]
assert all(r["boundary_and_protection_passed"] and not r["scientific_success"] for r in arms)
assert all(r["transfer_mean_nll_change"] > data["transfer_mean_nll_guard"] for r in arms)
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
    "axes.spines.right": False, "axes.edgecolor": "#CBD5E1", "axes.labelcolor": "#334155",
    "text.color": "#0F172A", "xtick.color": "#475569", "ytick.color": "#475569",
    "grid.color": "#E2E8F0", "grid.linewidth": .7, "svg.fonttype": "none",
    "pdf.fonttype": 42,
})
x = np.arange(4)
fig, axes = plt.subplots(1, 2, figsize=(11.6, 5.4))
fig.subplots_adjust(left=.075, right=.975, top=.77, bottom=.29, wspace=.27)
fig.text(.075, .94, "Preserving calibration did not preserve transfer quality",
         fontsize=18, weight="bold", va="top")
fig.text(.075, .87, "Frozen four-arm Pythia-14m edit  |  All target / protection checks passed",
         fontsize=11, color="#475569")
colors = {"calibration": "#2563EB", "transfer": "#D97706"}
labels = {"calibration": "Calibration (64 exposed rows)",
          "transfer": "First registered transfer test (32 rows)"}
for ax, metric in zip(axes, ("mean_nll_change", "mean_forward_kl")):
    for panel in ("calibration", "transfer"):
        vals = [r[panel + "_" + metric] for r in arms]
        ax.plot(x, vals, color=colors[panel], marker="o", markersize=6.5,
                linewidth=2.4, label=labels[panel])
        ax.annotate(f"{vals[-1]:.4f}", (x[-1], vals[-1]), xytext=(-7, 8),
                    textcoords="offset points", ha="right", color=colors[panel],
                    fontsize=10, weight="bold")
    ax.set_xticks(x, ["0", "0.1", "1", "10 (primary)"])
    ax.set_xlim(-.12, 3.18)
    ax.set_xlabel(r"Fixed calibration weight $\kappa$", labelpad=9)
    ax.grid(axis="y")
    ax.set_axisbelow(True)
axes[0].set_title("Label loss after the edit", loc="left", fontsize=12, weight="bold", pad=12)
axes[0].set_ylabel("Mean NLL change (nats)")
axes[0].set_ylim(-.075, 1.14)
axes[0].axhline(.01, color="#64748B", linestyle=(0, (4, 3)), linewidth=1.1)
axes[0].text(.03, .01 + .028, "Transfer acceptance: at most +0.01",
             fontsize=8.8, color="#64748B", transform=axes[0].get_yaxis_transform())
axes[1].set_title("Change from the parent distribution", loc="left",
                  fontsize=12, weight="bold", pad=12)
axes[1].set_ylabel(r"Mean $D_{\mathrm{KL}}(p_0\,\Vert\,p_U)$  (log scale)")
axes[1].set_yscale("log")
axes[1].set_ylim(.004, 1.5)
handles, legend_labels = axes[0].get_legend_handles_labels()
fig.legend(handles, legend_labels, loc="lower left", bbox_to_anchor=(.065, .102),
           ncol=2, frameon=False, fontsize=10)
fig.text(.075, .059, "Every arm failed the predeclared transfer NLL limit.  No arm was selected after testing.",
         fontsize=10, color="#9A3412")
fig.text(.075, .023, "Source: original RESULTS.json, SHA256 a24e332b…  |  Now exposed development data; no IID generalization claim.",
         fontsize=8.5, color="#64748B")
for extension in ("svg", "pdf", "png"):
    path = ROOT / ("OBSERVED_CALIBRATION_TRANSFER." + extension)
    if path.exists():
        raise FileExistsError(path)
    fig.savefig(path, dpi=180, facecolor="white")
plt.close(fig)
manifest = {"schema": "pft.functional-kl.observed-tradeoff-figure.v1",
            "scope": "Rendering of already recorded scalar results, not a new experiment.",
            "new_model_calls": 0, "new_solver_calls": 0,
            "source_results_sha256": data["source_results_sha256"],
            "files": {}}
for name in ("INPUTS.json", "plot_observed_tradeoff.py",
             "OBSERVED_CALIBRATION_TRANSFER.svg", "OBSERVED_CALIBRATION_TRANSFER.pdf",
             "OBSERVED_CALIBRATION_TRANSFER.png"):
    b = (ROOT / name).read_bytes()
    manifest["files"][name] = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
with (ROOT / "MANIFEST.json").open("x") as stream:
    json.dump(manifest, stream, indent=2)
    stream.write("\n")
print(json.dumps(manifest))
