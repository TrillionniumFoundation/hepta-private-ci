"""Render frozen saved quality and utility results; no generation or fitting."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    ROOT.parent/"independent_review/results_v1/RESULT.json": "23c5abe38766b5ca2827a7f8c064941a5674cd247cc070bc55e391cca7dc9c14",
    ROOT/"results_v1/RESULT.json": "6b1959bf4b53b256f33572dd3b797d15c2f343e3f2e910ec07f92e5f2f0a2616",
    ROOT/"results_v1/UTILITY_GRID.csv": "4d231f538b04210c414fadefe2b85623f7141310a937058bc958099b2daa89e2",
}
for path, digest in EXPECTED.items():
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Exact saved result required")
quality = json.loads(next(iter(EXPECTED)).read_text())
utility = json.loads((ROOT/"results_v1/RESULT.json").read_text())
with (ROOT/"results_v1/UTILITY_GRID.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
out = ROOT/"figures_v1"
out.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none",
                     "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(2, 2, figsize=(12.6, 8.7))
names = {"uniform7_euler": "Euler 7 / 14 NFE", "uniform8_euler": "Euler 8 / 16 NFE",
         "uniform4_heun": "Heun 4 / 16 NFE", "prefix7_finish": "Prefix + FINISH / 16 NFE",
         "uniform25_euler": "Euler 25 / 50 NFE"}
colors = {"uniform7_euler": "#64748b", "uniform8_euler": "#2563eb", "uniform4_heun": "#059669",
          "prefix7_finish": "#dc2626", "uniform25_euler": "#7c3aed"}
offsets = {"matched": {"uniform7_euler": (24, -20), "uniform8_euler": (18, 18),
                       "uniform4_heun": (-32, -28), "prefix7_finish": (-110, 15),
                       "uniform25_euler": (-70, 18)},
           "cyclic_shift_1": {"uniform7_euler": (18, -22), "uniform8_euler": (18, 18),
                              "uniform4_heun": (18, 7), "prefix7_finish": (-130, -25),
                              "uniform25_euler": (-100, 25)}}
for ax, context, title in zip(axes[0], ("matched", "cyclic_shift_1"),
                              ("A  Matched input: two quality directions", "B  Cyclic mismatch: retained adverse condition"),
                              strict=True):
    for row in quality["groups"]:
        if row["context"] != context or row["posterior"] != "both":
            continue
        method = row["method"]
        point = (row["mean_mse"], row["mean_defined_cohort_cosine"])
        ax.scatter(*point, s=65, color=colors[method], zorder=3)
        ax.annotate(names[method], point, xytext=offsets[context][method],
                    textcoords="offset points", fontsize=8.3, color=colors[method],
                    arrowprops={"arrowstyle": "-", "color": colors[method], "alpha": .65})
    ax.set_title(title, loc="left", fontweight="bold", fontsize=10.5)
    ax.set_xlabel("Standardized MSE  (lower is better)")
    ax.set_ylabel("Target cosine  (higher is better)")
    ax.grid(alpha=.18)
    if context == "matched":
        ax.set_xlim(.8, 1.62)
        ax.set_ylim(.828, .896)
    else:
        ax.set_xlim(2.82, 3.7)
        ax.set_ylim(.483, .528)
ax = axes[1, 0]
for posterior, color in (("mean", "#2563eb"), ("sampled", "#d97706")):
    selected = sorted((r for r in rows if r["context"] == "matched"
                       and r["posterior"] == posterior and float(r["eta"]) == 2
                       and float(r["alpha"]) <= .08), key=lambda r: float(r["alpha"]))
    ax.plot([float(r["alpha"]) for r in selected],
            [float(r["uniform4_heun"])-float(r["uniform8_euler"]) for r in selected],
            color=color, label=posterior+" posterior", linewidth=2)
    cross = next(s["analytic_risk_neutral_pair_switch"] for s in utility["strata"]
                 if s["context"] == "matched" and s["posterior"] == posterior)
    ax.axvline(cross, color=color, alpha=.25, linestyle=":")
ax.axhline(0, color="#475569", linewidth=1)
ax.set_title("C  Equal-cost utility depends on quality preference", loc="left", fontweight="bold", fontsize=10.5)
ax.set_xlabel(r"MSE-score preference $\alpha$")
ax.set_ylabel(r"Empirical CE$_2$(Heun) - CE$_2$(Euler 8)")
ax.ticklabel_format(axis="y", style="sci", scilimits=(0, 0))
ax.legend(loc="upper left", frameon=False)
ax.grid(alpha=.18)
ax.text(.98, .04, "Cosine favored at left; MSE score favored at right",
        ha="right", transform=ax.transAxes, fontsize=8.2, color="#475569")
ax = axes[1, 1]
labels = ["uniform7_euler", "uniform8_euler", "uniform4_heun", "uniform25_euler"]
positions = {name: i for i, name in enumerate(labels)}
alphas = [i/100 for i in range(13)]
matrix, ylabels = [], []
for posterior in ("mean", "sampled"):
    lookup = {round(float(r["alpha"]), 10): r for r in rows if r["context"] == "matched"
              and r["posterior"] == posterior and float(r["eta"]) == 2}
    for price in (0.0, .025, .1):
        matrix.append([positions[lookup[round(a, 10)]["chosen_at_"+str(price)]] for a in alphas])
        ylabels.append(posterior+" / price "+str(price))
image = ax.imshow(matrix, aspect="auto", interpolation="nearest", vmin=-.5, vmax=3.5,
                  cmap=ListedColormap([colors[n] for n in labels]),
                  extent=(-.005, .125, 5.5, -.5))
ax.set_yticks(range(6), ylabels, fontsize=8)
ax.set_xticks([0, .02, .04, .06, .08, .10, .12])
ax.set_xlabel(r"MSE-score preference $\alpha$ (registered grid)")
ax.set_title("D  Cost-aware catalogue choice at risk eta = 2", loc="left", fontweight="bold", fontsize=10.5)
bar = fig.colorbar(image, ax=ax, ticks=range(4), fraction=.045, pad=.03)
bar.ax.set_yticklabels(["E7", "E8", "H4", "E25"], fontsize=8)
fig.suptitle("From real integration outputs to an explicit empirical NDU objective", fontsize=15, fontweight="bold")
fig.text(.5, .018, "Same 8 contents, repeated seeds; post-observation analysis. Target quality is evaluation-only. No media mixing or trained controller.",
         ha="center", fontsize=9, color="#475569")
fig.tight_layout(rect=(0, .045, 1, .95), h_pad=2.2, w_pad=2)
for extension in ("png", "svg"):
    fig.savefig(out/("NDU_UTILITY_FRONTIER."+extension), dpi=180, facecolor="white")
plt.close(fig)
receipt = {"input_sha256": {str(p.relative_to(ROOT.parent)): h for p, h in EXPECTED.items()},
           "new_model_calls": 0, "new_fits": 0,
           "files": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                     for p in sorted(out.iterdir()) if p.suffix in {".png", ".svg"}}}
(out/"PLOT_INPUTS.json").write_text(json.dumps(receipt, indent=2)+"\n")
print(json.dumps(receipt))


