"""Plot saved duration results; no solver, sampler, or model execution."""
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
source = root / "results_v1" / "CASES.jsonl"
raw = source.read_bytes()
if hashlib.sha256(raw).hexdigest() != "5d1228de29fb11eb24b4e494efda7d14b81b983c287c1c0c251b06350496e26f":
    raise RuntimeError("Original duration result identity differs")
cases = {r["case"]: r for r in map(json.loads, raw.decode().splitlines())}
budgets = [0.375, 0.625, 0.875, 1.375, 2.375]
values = [cases[f"single/{b}/value"]["actual"] for b in budgets]
alternatives = cases["refinement/independent_value"]["details"]["decision"]["alternatives"]
durations = [r["duration"] for r in alternatives]
utility = [r["value"] for r in alternatives]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "savefig.facecolor": "white"})
fig, axes = plt.subplots(1, 2, figsize=(12, 4.7), constrained_layout=True)
axes[0].plot(budgets, values, "o-", color="#15648a", linewidth=2, label="Duration choice (q = 0.5)")
axes[0].plot([0.875, 2.375], [cases["maxcap/0.875"]["actual"], cases["maxcap/2.375"]["actual"]], "s--", color="#bc503f", linewidth=1.8, label="Forced maximum duration")
axes[0].set(xlabel="Initial physical budget", ylabel="Recursive utility value", title="Budget expands the feasible choices")
axes[0].annotate("Unused budget is allowed", (1.375, values[-1]), xytext=(0.8, 0.08), arrowprops={"arrowstyle": "->", "color": "#52606d"})
axes[1].plot(durations, utility, "o-", markersize=4, color="#15648a", linewidth=1.5, label="Saved q = 0.25 candidates")
coarse = cases["single/2.375/value"]["actual"]
fine = cases["refinement/independent_value"]["actual"]
axes[1].scatter([1], [coarse], s=100, facecolors="white", edgecolors="#bc503f", linewidths=2, zorder=4, label="q = 0.5 choice: L = 1")
axes[1].scatter([1.25], [fine], s=80, marker="D", color="#2a876e", zorder=5, label="q = 0.25 choice: L = 1.25")
axes[1].axhline(0, color="#aab3bd", linewidth=0.8)
axes[1].set(xlabel="Planned action duration L", ylabel="Candidate utility value", title="Longer waiting can reduce utility")
for ax in axes:
    ax.grid(alpha=0.16)
    ax.legend(frameon=False, loc="lower left", fontsize=9)
fig.suptitle("First-passage duration control: original 34-case experiment", fontsize=15)
fig.savefig(root / "DURATION_CONTROL.png", dpi=180)
fig.savefig(root / "DURATION_CONTROL.svg")
plt.close(fig)
print(json.dumps({"source_sha256": hashlib.sha256(raw).hexdigest(), "rendered_from_saved_records_only": True, "solver_calls": 0, "model_calls": 0}))
