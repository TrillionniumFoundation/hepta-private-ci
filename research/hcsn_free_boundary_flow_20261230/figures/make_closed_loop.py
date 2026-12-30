"""Plot frozen observed results; no numerical model or qualification execution."""

import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullLocator

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "cloud/colab_closed_loop/closed_loop.json"
EXPECTED = "378d16110cb2b1c38a5418d74d0729ebaa2125452140f9baf0f3f2b796caf43a"
raw = SOURCE.read_bytes()
if hashlib.sha256(raw).hexdigest() != EXPECTED:
    raise ValueError("frozen result identity mismatch")
result = json.loads(raw)
if not result["all_passed"] or result["checks"] != 301:
    raise ValueError("unexpected stored qualification outcome")

plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titleweight": "bold",
                     "svg.hashsalt": "hcsn-closed-loop-fbd3-20261230"})
fig, axes = plt.subplots(1, 3, figsize=(15, 4.4), constrained_layout=True)
colors = ("#1b4965", "#ca6702", "#277c6b")
case = result["BP_cases"][0]
times = [k * case["duration"] / case["steps"] for k in range(case["steps"] + 1)]
for index, (name, color) in enumerate(zip(("Near", "Far", "Recovery"), colors)):
    axes[0].plot(times, [p[0][index] for p in case["p_history"]],
                 marker="o", markersize=3, color=color, label=name)
axes[0].set(title="Complete feedback: cell 0", xlabel="Time", ylabel="State probability")
axes[0].set_ylim(0, 0.6)
axes[0].legend(frameon=False, loc="best")

convergence = result["time_convergence"]
ns = [x["steps"] for x in convergence["grids"]]
errors = [x["weighted_state_error"] for x in convergence["grids"]]
axes[1].loglog(ns, errors, "o-", color=colors[0], label="Observed state error")
axes[1].loglog(ns, [errors[0] * ns[0] / n for n in ns], "--",
               color=colors[1], label="1/N reference")
axes[1].set(title="Continuous-time convergence", xlabel="Steps N", ylabel="Weighted state error")
axes[1].set_xticks(ns, [str(x) for x in ns])
axes[1].xaxis.set_minor_locator(NullLocator())
axes[1].legend(frameon=False)
axes[1].text(0.03, 0.04, "Observed orders: 1.036, 1.018", transform=axes[1].transAxes)

contract = result["contraction"]
for key, style, color, label in (
    ("discrete_distances", "-", colors[0], "Discrete distance"),
    ("continuous_distances", "--", colors[2], "Continuous reference"),
    ("discrete_bound", "-", colors[1], "Discrete bound"),
    ("continuous_bound", ":", "#8854a0", "Continuous bound"),
):
    axes[2].semilogy(contract["times"], contract[key], style, color=color, label=label)
axes[2].set(title="Two complete initial states", xlabel="Time", ylabel="Weighted distance")
axes[2].legend(frameon=False, fontsize=9)
for ax in axes:
    ax.grid(alpha=0.18, which="both")
fig.suptitle("Two-cell HCSN qualification | fixed financial features | Colab CPU",
             fontsize=13, fontweight="bold")
fig.savefig(ROOT / "figures/closed_loop.png", dpi=170,
            metadata={"Description": "Plots only frozen result " + EXPECTED})
fig.savefig(ROOT / "figures/closed_loop.svg",
            metadata={"Description": "Plots only frozen result " + EXPECTED, "Date": None})
plt.close(fig)
