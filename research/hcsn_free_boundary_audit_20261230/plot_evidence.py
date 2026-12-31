"""Render saved evidence and an explicit proved rate formula; no qualification runs."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
data=json.loads((HERE/"FIGURE_DATA.json").read_text())
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,
                     "axes.spines.right":False,"figure.dpi":150,"savefig.dpi":180})
fig,axes=plt.subplots(1,3,figsize=(14.5,4.8),layout="constrained")
blue,orange,grey="#246998","#C66A32","#68747F"
p=data["phase"]
mu=np.linspace(p["mu_min"],p["mu_max"],501)
rate=np.where(mu<0,-mu/(p["a"]-mu*p["h"]),0.)
ax=axes[0]
ax.plot(mu,rate,color=blue,lw=2.6)
ax.axvline(0,color=grey,lw=1,ls="--")
ax.scatter([0],[0],s=32,color=blue,zorder=4)
ax.set(title="A  Proved long-run firing rate",xlabel="Drift  mu",ylabel="Events / physical time")
ax.text(.98,.95,"a = 0.85, h = 0.2\nFixed-coefficient process",transform=ax.transAxes,ha="right",va="top",fontsize=9)
ax.text(.98,.06,"Kink at mu = 0",transform=ax.transAxes,ha="right",fontsize=9)
ax.grid(axis="y",alpha=.15)
r=data["repair"];ax=axes[1];x=np.array([0.,1.]);width=.32
for shift,vals,label,color in [(-width/2,[r["hcsn24"],r["hcsn25"]],"HCSN",blue),
                              (width/2,[r["ewma24"],r["ewma25"]],"EWMA",orange)]:
    bars=ax.bar(x+shift,vals,width,label=label,color=color)
    for rect,value in zip(bars,vals):
        ax.text(rect.get_x()+rect.get_width()/2,value*1.10,f"{value:.2f}",ha="center",fontsize=9)
ax.axhline(r["budget"],color="#30363A",lw=1.4,ls="--")
ax.text(.98,4.1,"Budget 4",transform=ax.get_yaxis_transform(),ha="right",va="bottom",fontsize=9)
ax.set_yscale("log");ax.set_ylim(2.7,3500)
ax.set_xticks(x,["Original 24D","+ belief score (25D)"])
ax.set(title="B  Exact repair-cost lower bounds",ylabel="TRAIN RMS-weighted L1 cost")
ax.legend(frameon=False,loc="upper right",fontsize=9)
ax.grid(axis="y",alpha=.12,which="major")
c=data["cdf_ns"];ax=axes[2]
names=["Old HIA","New HIA","SciPy"];vals=[c["old_hia"],c["new_hia"],c["scipy"]]
bars=ax.barh(names,vals,color=[grey,blue,orange],height=.55)
ax.invert_yaxis();ax.set_xlim(0,5200)
for rect,value in zip(bars,vals):
    ax.text(value+85,rect.get_y()+rect.get_height()/2,f"{value:,.1f}",va="center",fontsize=9)
ax.set(title="C  Recorded public CDF timing",xlabel="Nanoseconds per call; lower is better")
ax.grid(axis="x",alpha=.15)
fig.suptitle("HCSN: exact structure, constrained edits, and measured execution",fontsize=14,fontweight="bold")
fig.supxlabel("A: analytic illustration, no new simulation.  B: both 25D edits still fail budget 4.  C: one recorded CPU benchmark.",fontsize=9)
for ext in ("png","pdf"):
    fig.savefig(HERE/("HCSN_R2_Evidence_Summary."+ext),facecolor="white")
plt.close(fig)
