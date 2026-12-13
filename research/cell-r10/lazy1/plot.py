"""Optional figure for the measured traces. All axes are empirical."""
from verify import HERE, TASKS, read
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import math

plt.rcParams.update({"font.size": 10, "axes.labelcolor": "#344256", "text.color": "#17263b",
                     "xtick.color": "#344256", "ytick.color": "#344256",
                     "axes.edgecolor": "#c9d3df", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "axes.titlepad": 10})
maximum_ms = max(int(r["batch_ns"]) for src in TASKS for r in read(HERE / (src + ".csv"))
                 if r["mode"] == "same") / 1e6
limit = 25 * math.ceil(1.02 * maximum_ms / 25)
fig, axes = plt.subplots(2, 3, figsize=(12, 6.8))
fig.subplots_adjust(left=.085, right=.98, top=.825, bottom=.13, hspace=.63, wspace=.26)
fig.text(.085, .94, "First-round routing  /  post-hoc replay", fontsize=18, fontweight="bold")
fig.text(.085, .894, "Both passes of the “same” policy are shown above. The lower panels vary the price while holding each policy fixed.", color="#435876")
colors = ["#007d77", "#c45122"]
price = read(HERE / "price.csv")
for j, (tag, label) in enumerate(zip(TASKS, ("WikiQA", "InsuranceQA", "CodeSearchNet  ·  paths only"))):
    data = read(HERE / (tag + ".csv"))
    ax, bx = axes[:, j]
    ax.set_title(label)
    for engine, legend, color in zip(("direct", "pocket"), ("Direct", "PocketFlow"), colors):
        t = sorted(int(r["batch_ns"]) / 1e6 for r in data
                   if r["mode"] == "same" and r["engine"] == engine)
        ax.step([0, *t, limit], [0, *np.arange(1, len(t)+1)/len(t), 1],
                where="post", lw=1.8, label=legend, color=color)
    ax.set_xlim(0, limit)
    ax.set_ylim(0, 1.04)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_xlabel("Batch elapsed time (ms)")
    bx.axhline(0, color="#667384", lw=1)
    bx.axvline(.02, color="#667384", lw=1, ls=":")
    base = next(int(r["hits"]) for r in price if r["task"] == tag and r["mode"] == "cheap")
    for mode, legend, color in zip(("same", "paid"), ("same = gap", "Always rerank"), colors):
        group = [r for r in price if r["mode"] == mode and r["task"] == tag]
        bx.plot([float(r["unit_cost"]) for r in group], [float(r["net"])-base for r in group],
                color=color, lw=2, label=legend)
    bx.set_xlim(0, .1)
    bx.set_xlabel("Price per rerank (hit units)")
    for pane in (ax, bx):
        pane.set_axisbelow(True)
        pane.grid(axis="y", color="#e2e8f0")
    if not j:
        ax.set_ylabel("Batches completed")
        bx.set_ylabel("Net hits vs. no reranking")
        ax.legend(loc="lower right", frameon=False, fontsize=9)
        bx.legend(loc="lower left", frameon=True, facecolor="white", edgecolor="none", framealpha=1, fontsize=9)
fig.text(.085, .032, "Dotted line at 0.02. Curves show the answerable subset. Batch latency excludes queueing and index creation.",
         color="#435876", fontsize=9)
fig.savefig(HERE / "curves.png", dpi=155)
