"""Figures from retained measurements and the pinned financial operator."""
import importlib.util
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
source = ROOT / "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py"
spec = importlib.util.spec_from_file_location("plot_hx", source)
hx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hx)
flow = json.loads((ROOT / "tools/hcsn/parameter_flow_20261230/results.json").read_text())
edit = json.loads((ROOT / "tools/hcsn/replayed_feature_edit_20261230/QUALIFICATION.json").read_text())
cloud = json.loads((HERE / "hcsn_cloud_results.json").read_text())
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "savefig.facecolor": "white"})
fig, axes = plt.subplots(2, 2, figsize=(13, 9), constrained_layout=True)
x = np.linspace(-.12, 1.4, 240)
features = []
for distance in x:
    if distance <= 0:
        features.append([0., 1., 1.])
    else:
        b, e, f, g, _ = hx.evaluate(hx.BASE, distance, coordinate="log_distance")[0]
        features.append([e / (e + b), g, f])
features = np.asarray(features)
for i, (label, color) in enumerate(zip(["Call: E / (E + b)", "Discounted hitting risk: G", "Hitting probability: F"],
                                      ["#157A6E", "#CC6F2B", "#5459A8"])):
    axes[0, 0].plot(x, features[:, i], lw=2, label=label, color=color)
axes[0, 0].axvline(0, color="#666666", lw=1, ls="--")
axes[0, 0].set(xlabel="Log safety margin  log(V / b)", ylabel="Channel value",
               title="A  Continuous channels; the risk extension retains a kink")
axes[0, 0].legend(frameon=False, fontsize=9)
for data, label, style in [(flow, "Local", "o-"), (cloud["parameter_flow"], "Colab", "x--")]:
    trace = np.asarray(data["loss_history"])
    axes[0, 1].semilogy(np.arange(len(trace)), trace / trace[0], style, label=label, markersize=4)
axes[0, 1].set(xlabel="Accepted bounded gradient steps", ylabel="Loss / initial loss",
               title="B  Two-layer numerical control fit (not a language task)")
axes[0, 1].legend(frameon=False)
full = np.asarray(flow["analytic_scaled_gradients"]).ravel()
frozen = np.asarray(flow["frozen_boundary_scaled_gradients"]).ravel()
indices = np.arange(len(full))
axes[1, 0].bar(indices - .18, full, width=.36, color="#157A6E", label="Full boundary derivative")
axes[1, 0].bar(indices + .18, frozen, width=.36, color="#CC6F2B", label="Frozen boundary derivative")
axes[1, 0].axhline(0, color="#666666", lw=.7)
axes[1, 0].set_xticks(indices, [f"{i+1}:{n}" for i in range(2) for n in flow["parameter_names"]], rotation=70)
axes[1, 0].set(ylabel="Loss derivative in scaled coordinates",
               title="C  Identical forward; omitting boundary terms corrupts gradients")
axes[1, 0].legend(frameon=False, fontsize=9)
values = [edit["naive_frozen_key_edit"]["actual_new_core_protected_max_abs_change"],
          edit["actual_full_replay_protected_max_abs_change"],
          edit["holdout"]["compensated_max_abs_change"]]
bars = axes[1, 1].bar(["Old-key edit\nprotected histories", "New replay edit\nprotected histories", "New replay edit\nunfit histories"],
                       values, color=["#888888", "#157A6E", "#CC6F2B"], width=.58)
axes[1, 1].set_yscale("log")
axes[1, 1].set_ylim(1e-9, 1)
for bar, value in zip(bars, values):
    axes[1, 1].text(bar.get_x()+bar.get_width()/2, value*1.7, f"{value:.3g}", ha="center")
axes[1, 1].axhline(2e-6, color="#157A6E", ls="--", lw=1, label="Finite replay budget")
axes[1, 1].set(ylabel="Maximum absolute output change",
               title="D  Exact replay protection does not establish future retention")
axes[1, 1].legend(frameon=False, fontsize=9)
fig.suptitle("HCSN free-boundary audit | measured results, 30 Dec 2026", fontsize=16)
fig.savefig(HERE / "HCSN_Free_Boundary_Results.png", dpi=170)
fig.savefig(HERE / "HCSN_Free_Boundary_Results.pdf")
print("Saved measured-results figure as PNG and PDF")
