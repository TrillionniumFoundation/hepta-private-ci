"""Render the saved finite qualification results, without rerunning inference."""

import json
import gzip
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


root = Path(__file__).parent
cpu = json.loads((root / "evidence/cpu_result.json").read_text())
with gzip.open(root / "evidence/gpu_result.json.gz", "rt") as handle:
    gpu = json.load(handle)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.labelcolor": "#334155",
                     "xtick.color": "#334155", "ytick.color": "#334155"})
fig, axes = plt.subplots(1, 3, figsize=(14.4, 4.7), gridspec_kw={"width_ratios": [1.1, 1.1, 1]})
teal, violet, amber = "#087f8c", "#6554c0", "#d2902b"

x = np.arange(2)
before = [cpu["parent_declared_history"][0], cpu["new_rule_before"][0]]
after = [cpu["history_retained"][0], cpu["new_rule_after"][0]]
denom = np.array([18, 9])
axes[0].bar(x-.18, 100*np.array(before)/denom, .34, color=teal, label="Before edit")
axes[0].bar(x+.18, 100*np.array(after)/denom, .34, color=violet, label="After edit")
for offset, numbers in ((-.18, before), (.18, after)):
    for i, number in enumerate(numbers):
        axes[0].text(x[i]+offset, 100*number/denom[i]+4, f"{number}/{denom[i]}", ha="center", fontsize=10)
axes[0].set_xticks(x, ["Historical risk\n18 cases", "New observation rule\n9 cases"])
axes[0].set_ylim(0, 125)
axes[0].set_yticks([0, 25, 50, 75, 100])
axes[0].set_ylabel("Target actions matched (%)")
axes[0].set_title("A  Actual weight edit", loc="left", pad=17)
axes[0].legend(loc="upper left", bbox_to_anchor=(0, -.22), frameon=False, ncol=2, fontsize=9)

values = [cpu["history_retained"][0]] + [row["correct_history"] for row in cpu["ablations"]]
axes[1].bar(np.arange(3), values, color=[violet, amber, amber], width=.65)
for i, number in enumerate(values):
    axes[1].text(i, number+.7, f"{number}/18", ha="center", fontsize=10)
axes[1].set_xticks(np.arange(3), ["Full\nreadout", "No ready\nreadout", "No 16 s\nmemory readout"])
axes[1].set_ylim(0, 22.5)
axes[1].set_yticks([0, 6, 12, 18])
axes[1].set_ylabel("Historical tasks matched")
axes[1].set_title("B  Two channel interventions", loc="left", pad=17)

hia_error = max(cpu["hia"][name]["maximum_head_error"] for name in ("before", "after"))
errors = [hia_error] + [max(row["max_absolute_error"]["heads"] for row in gpu["results"]
                          if row["dtype"] == name) for name in ("float32", "float64")]
axes[2].bar(np.arange(3), errors, color=[teal, violet, "#4a7fa5"], width=.62)
for i, number in enumerate(errors):
    axes[2].text(i, number*2.3, f"{number:.2e}", ha="center", fontsize=10)
axes[2].set_xticks(np.arange(3), ["HIA\nQ24", "GPU\nfloat32", "GPU\nfloat64"])
axes[2].set_yscale("log")
axes[2].set_ylim(1e-17, 1e-4)
axes[2].set_yticks([1e-16, 1e-12, 1e-8, 1e-4])
axes[2].set_ylabel("Maximum absolute head error vs CPU")
axes[2].set_title("C  Actual numerical execution", loc="left", pad=17)
for axis in axes:
    axis.set_axisbelow(True)
    axis.grid(axis="y", alpha=.18)
fig.suptitle("Directly programmed HCSN stem: finite qualification", x=.06, ha="left", y=.985,
             fontsize=17, fontweight="bold", color="#17283e")
fig.text(.06, .92, "CPU construction and explicit rule editing  |  1,144 stored coefficients  |  Zero optimizer / backward steps",
         fontsize=11, color="#526174")
fig.subplots_adjust(left=.06, right=.985, top=.78, bottom=.26, wspace=.37)
fig.text(.06, .035, "Known structured observations; no language, vision or device benchmark.  GPU: AMD Radeon 890M.\n"
         "HIA: 108/108 event actions agree. GPU: 216/216 agree. Maximum float32 clock error: 1.53e-6 seconds.",
         fontsize=9, color="#526174", linespacing=1.5)
folder = root / "figures"
folder.mkdir(exist_ok=True)
fig.savefig(folder / "qualification.png", dpi=200, facecolor="white")
fig.savefig(folder / "qualification.svg", facecolor="white")
plt.close(fig)
