"""Render preserved evidence and one proved formula; no scientific qualification."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
data = json.loads((HERE/"FIGURE_DATA.json").read_text())
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150, "savefig.dpi": 180})
fig, axes = plt.subplots(1, 3, figsize=(15.6, 5.1), layout="constrained")
blue, orange, grey = "#246998", "#C66A32", "#68747F"
p = data["phase"]
mu = np.linspace(p["mu_min"], p["mu_max"], 501)
rate = np.where(mu < 0, -mu/(p["a"]-mu*p["h"]), 0.)
ax = axes[0]
ax.plot(mu, rate, color=blue, lw=2.6)
ax.axvline(0, color=grey, lw=1, ls="--")
ax.scatter([0], [0], s=32, color=blue, zorder=4)
ax.set(title="A  Proved long-run firing rate", xlabel="Drift  mu",
       ylabel="Events / physical time")
ax.text(.98, .95, "a = 0.85, h = 0.2\nFixed-coefficient process",
        transform=ax.transAxes, ha="right", va="top", fontsize=9)
ax.text(.98, .06, "Kink at mu = 0", transform=ax.transAxes, ha="right", fontsize=9)
ax.grid(axis="y", alpha=.15)

r = data["repair"]
ax = axes[1]
x = np.arange(3, dtype=float)
for offset, name, label, color in [(-.18, "hcsn", "HCSN", blue), (.18, "ewma", "EWMA", orange)]:
    lo = np.array(r[name+"_lower"])
    hi = np.array(r[name+"_actual_f32"])
    ax.errorbar(x+offset, hi, yerr=np.vstack([hi-lo, np.zeros(3)]),
                fmt="o", ms=5, capsize=4, lw=2.5, color=color, label=label)
    for xx, val in zip(x+offset, hi):
        txt = f"{val:.3f}" if val < 1 else f"{val:.1f}"
        ax.text(xx, val*1.34, txt, ha="center", va="bottom", fontsize=8)
ax.axhline(r["budget"], color="#30363A", lw=1.4, ls="--")
ax.text(.98, 4.15, "Budget 4", transform=ax.get_yaxis_transform(),
        ha="right", va="bottom", fontsize=9)
ax.set_yscale("log")
ax.set_ylim(.25, 3800)
ax.set_xlim(-.55, 2.55)
ax.set_xticks(x, ["24D\noriginal", "25D\n+ scalar b", "48D\n+ joint q"])
ax.set(title="B  Fixed-TRAIN edit feasibility",
       ylabel="RMS-weighted L1 update (log scale)")
ax.text(.98, .985, "Interval: dual bound to stored cost\nDot: actual F32 candidate",
        transform=ax.transAxes, ha="right", va="top", fontsize=8)
ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1., .84), fontsize=9)
ax.grid(axis="y", alpha=.12)

c = data["cdf_ns"]
ax = axes[2]
names = ["Old HIA", "New HIA", "SciPy"]
vals = [c["old_hia"], c["new_hia"], c["scipy"]]
bars = ax.barh(names, vals, color=[grey, blue, orange], height=.55)
ax.invert_yaxis()
ax.set_xlim(0, 5200)
for rect, value in zip(bars, vals):
    ax.text(value+85, rect.get_y()+rect.get_height()/2,
            f"{value:,.1f}", va="center", fontsize=9)
ax.set(title="C  Recorded public CDF timing",
       xlabel="Nanoseconds per call; lower is better")
ax.grid(axis="x", alpha=.15)
fig.suptitle("HCSN: exact structure, constrained edits, and measured execution",
             fontsize=14, fontweight="bold")
fig.supxlabel("A: analytic illustration.  B: 48D fields pass TRAIN budget; representation changes are explicit.  C: one recorded CPU benchmark.",
              fontsize=9)
for ext in ("png", "pdf"):
    fig.savefig(HERE/("HCSN_R2_Evidence_Summary."+ext), facecolor="white")
plt.close(fig)

