"""Plot retained finite-menu rows; no model, candidate import or solver."""
import json
from fractions import Fraction
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
rows = [json.loads(line) for line in (root/"ROWS.jsonl").read_text().splitlines()]
def number(x): return float(Fraction(x))
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False})
fig, axes = plt.subplots(2,2,figsize=(11.5,7.5),sharex=True,sharey=True)
for ax, profile in zip(axes.flat, ("Q1-A","Q1-B","Q1-C","Q1-D")):
    chosen = [r for r in rows if r["kind"]=="Q1" and r["profile"]==profile]
    decisions = [next(d for d in r["decisions"] if d["Gbar"]=="-5/8" and d["actual_displacement"]=="-1/16") for r in chosen]
    k = np.array([r["k"] for r in chosen])
    lower = np.array([number(d["raw_S23_expression"]) if d["raw_S23_expression"] is not None else np.nan for d in decisions])
    available = np.array([d["global_bound_available"] for d in decisions])
    accepted = np.array([d["adopt"] for d in decisions])
    gain = number(decisions[0]["actual_gain"]["lo"])
    ax.axvspan(40,88,color="#e9f4f0",zorder=0,label="Finite moment event")
    ax.axhline(0,color="#6b7280",lw=0.9)
    ax.plot(k,lower,color="#aeb7c3",lw=1.2,ls="--",label="Expression outside admitted event")
    ax.plot(k,np.where(available,lower,np.nan),color="#155e75",lw=2.2,label="Admitted improvement lower bound")
    ax.scatter(k[accepted],lower[accepted],color="#15803d",s=12,zorder=3,label="Positive lower bound")
    ax.axhline(gain,color="#9a3412",lw=1.7,label="Saved true gain enclosure lower edge")
    ax.set_title(f"{profile}: beta={chosen[0]['beta']}, lambda={chosen[0]['lambda']}",loc="left",fontweight="bold")
    ax.set_xlim(0,128);ax.set_ylim(-0.075,0.04);ax.grid(axis="y",color="#e5e7eb",lw=.65)
    ax.set_xticks([0,32,40,64,88,96,128])
    ax.text(.97,.07,f"{accepted.sum()} adopted / 129 types",transform=ax.transAxes,ha="right",color="#166534")
for ax in axes[1]: ax.set_xlabel("Bernoulli count k in the complete n = 128 menu")
for ax in axes[:,0]: ax.set_ylabel("NDU gain / improvement lower bound")
handles, labels=axes.flat[0].get_legend_handles_labels()
fig.legend(handles,labels,loc="lower center",ncol=2,frameon=False,bbox_to_anchor=(.5,.045))
fig.suptitle("Finite-menu improvement bounds and retained oracle gains",x=.09,ha="left",fontweight="bold",fontsize=15)
fig.text(.09,.925,"Fixed direction: Gbar = -5/8, displacement = -1/16. All 129 types retained in each profile.",fontsize=10)
fig.text(.09,.018,"Saved-result visualization only: no fresh samples, no neural forward/backward, no parameter update.",fontsize=9,color="#4b5563")
fig.subplots_adjust(left=.09,right=.98,top=.865,bottom=.235,hspace=.30,wspace=.12)
for ext in ("png","pdf","svg"): fig.savefig(root/f"R361_Finite_Improvement_Bounds.{ext}",dpi=180)
print(json.dumps({"figures":["R361_Finite_Improvement_Bounds.png","R361_Finite_Improvement_Bounds.pdf","R361_Finite_Improvement_Bounds.svg"],"rows_plotted":516,"new_science_runs":0}))
