from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
root=Path("/tmp")
data=json.loads((root/"HCSN_Bounded_Feedback_Comparison_20270102.json").read_text())
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"axes.titlesize":13,"axes.spines.top":False,"axes.spines.right":False})
fig,axs=plt.subplots(1,2,figsize=(12.4,4.4),layout="constrained")
rows=data["baseline"]+data["constant_plus_u"]
vals=[r["error"] for r in rows]
axs[0].bar(range(4),vals,color=["#9c6d45","#77a9b7","#3e7d91","#154c63"],width=.62)
axs[0].set_yscale("log");axs[0].set_ylim(2e-6,9e-3)
axs[0].set_xticks(range(4),["Upwind\n1200 × 1200","Central\n225 × 260","Central\n450 × 1040","Central\n900 × 4160"])
axs[0].set_ylabel("Absolute first-hit probability error")
axs[0].set_title("Constant +U: independent analytic reference",loc="left",pad=14)
for i,v in enumerate(vals):axs[0].text(i,v*1.18,f"{v:.3g}",ha="center",va="bottom",fontsize=10)
axs[0].grid(axis="y",alpha=.2);axs[0].set_axisbelow(True)
x=np.arange(2);w=.31
axs[1].bar(x-w/2,[21,22],w,label="Pure bisection",color="#9c6d45")
axs[1].bar(x+w/2,[6,6],w,label="Safeguarded Newton",color="#154c63")
for i,v in enumerate([21,22]):axs[1].text(i-w/2,v+.45,str(v),ha="center")
for i in range(2):axs[1].text(i+w/2,6.45,"6",ha="center")
axs[1].set_xticks(x,["Bounded optimum","Clipped free policy"])
axs[1].set_ylim(0,26);axs[1].set_ylabel("Complete PDE solve calls")
axs[1].set_title("Same grid and risk tolerance: ε = 0.35",loc="left",pad=14)
axs[1].legend(frameon=False,loc="upper left",bbox_to_anchor=(0,-.13),ncol=2,fontsize=10)
axs[1].grid(axis="y",alpha=.2);axs[1].set_axisbelow(True)
fig.suptitle("HCSN bounded feedback — measured numerical improvements",fontsize=16,weight="bold")
fig.savefig(root/"HCSN_Bounded_Feedback_Comparison_20270102.png",dpi=180,bbox_inches="tight")
fig.savefig(root/"HCSN_Bounded_Feedback_Comparison_20270102.pdf",bbox_inches="tight")
