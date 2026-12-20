#!/usr/bin/env python3
"""Render frozen results without new training or optimization."""
import gzip
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
inputs = {"COST_RESULTS.json": gzip.decompress((ROOT / "COST_RESULTS.json.gz").read_bytes()),
          "QUALITY_RESULTS.json": (ROOT / "QUALITY_RESULTS.json").read_bytes()}
cost, quality = [json.loads(raw)["attempts"][0] for raw in inputs.values()]
assert cost["status"] == quality["status"] == "complete"
plt.rcParams.update({"font.size": 10, "svg.fonttype": "none",
                     "svg.hashsalt": "hepta-output-control-20261214",
                     "axes.spines.top": False, "axes.spines.right": False})
fig, (left, right) = plt.subplots(1, 2, figsize=(13.8, 5))
fig.subplots_adjust(left=.06, right=.985, bottom=.22, top=.78, wspace=.28)
fig.suptitle("Finite joint-generation control: utility, work and quality",
             y=.98, fontsize=16, fontweight="bold")
fig.text(.5, .91, "Fixed 16-state model, 128 contexts; modelled work is not hardware time", ha="center")
fronts = cost["frontiers"]["expected_net_utility"]
for key, label, color in [("oracle", "Expected-value oracle", "#334155"),
        ("seed_uniform_greedy", "Learned: equal seed mixture", "#047857"),
        ("classical_baseline_pool", "Pooled comparison baselines", "#b45309")]:
    nodes = fronts[key]
    left.plot([v["work"] for v in nodes], [v["utility"] for v in nodes],
              marker="o", linewidth=2, color=color, label=label)
learned = fronts["seed_uniform_greedy"][-1]
weight_full = 1 / (learned["work"] - 1)
at_two = -.02 + weight_full * (learned["utility"] + .02)
left.annotate(f"Work = 2 mixture:\n{100*(1-weight_full):.2f}% immediate, zero-quality emits",
              xy=(2, at_two), xytext=(1.45, .19), fontsize=9,
              arrowprops={"arrowstyle": "->", "color": "#475569"})
left.set(title="A. Randomized expected-work frontiers", xlabel="Expected modelled work",
         ylabel="Expected net utility", xlim=(.9, 5.12), ylim=(-.035, .30))
left.legend(loc="lower right", fontsize=8, frameon=False)
left.grid(axis="y", alpha=.18)
thresholds = ["positive", "0.16", "0.32", "0.4", "1.0"]
rows = {(r["policy"], r["quality_threshold"]): r for r in quality["rows"] if r["cap"] == 5}
counts = {}
for column, (policy, label, color) in enumerate([
        ("reachability_oracle", "Known-model upper bound", "#334155"),
        ("seed11_greedy", "Learned seed 11", "#6b7280"),
        ("seed29_greedy", "Learned seed 29", "#059669"),
        ("seed47_greedy", "Learned seed 47", "#d97706")]):
    values = [rows[policy, q]["chance_counts"]["0.9"]["feasible"] for q in thresholds]
    counts[policy] = values
    bars = right.bar(np.arange(5) + (column - 1.5)*.18, values, width=.18, color=color, label=label)
    for index in (3, 4):
        right.text(bars[index].get_x() + .09, values[index] + 2, str(values[index]),
                   ha="center", fontsize=8)
right.set(title="B. Contexts meeting a 90% quality requirement",
          xlabel="Required terminal quality (B=5, H=4)", ylabel="Feasible contexts out of 128",
          ylim=(0, 140), yticks=[0, 32, 64, 96, 128])
right.set_xticks(np.arange(5), ["> 0", "0.16", "0.32", "0.40", "1.00"])
right.grid(axis="y", alpha=.18)
right.set_axisbelow(True)
right.legend(loc="upper right", fontsize=8, frameon=False)
fig.text(.06, .085,
         "A: mixtures allocate work across requests; quality is not guaranteed per request.\n"
         "B: under the unchanged model, only 11/128 contexts can meet quality >= 0.4 at 90%.",
         fontsize=9, color="#334155", linespacing=1.6)
fig.savefig(ROOT / "SUMMARY_FIGURE.svg", metadata={"Date": None})
fig.savefig(ROOT / "SUMMARY_FIGURE.png", dpi=150, metadata={"Software": "matplotlib"})
plt.close(fig)
evidence = {"schema": "hepta.output-control.summary-figure.v1", "source_attempt_index": 0,
            "training_updates": 0, "new_optimization_runs": 0,
            "source_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in inputs.items()},
            "matplotlib": matplotlib.__version__, "quality_feasible_counts": counts,
            "work_two_immediate_emit_fraction": 1-weight_full,
            "artifacts_sha256": {n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest()
                                  for n in ("SUMMARY_FIGURE.svg", "SUMMARY_FIGURE.png")}}
(ROOT / "SUMMARY_FIGURE.json").write_text(json.dumps(evidence, indent=2) + "\n")
print(json.dumps(evidence))
