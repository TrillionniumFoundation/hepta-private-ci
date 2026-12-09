"""Plot measured held-out paired outcomes and new evidence costs."""
import json
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

scores=Path(sys.argv[1])
out=Path(sys.argv[2])
data=json.loads((scores/"summary.json").read_text())["test"]
fig,axes=plt.subplots(1,2,figsize=(10.3,3.65),gridspec_kw={"width_ratios":[1.05,1]})
styles=[("deterministic","Exact arithmetic","#376775","o"),("raw","Qwen · country likelihood","#a14439","s"),("calibrated","Qwen · null-calibrated","#4b55ab","D")]
for i,(method,label,color,marker) in enumerate(styles):
 rows=data["deterministic"] if method=="deterministic" else data["models"]
 y=[rows[f"{method}/value/never"]["correct"], rows[f"{method}/value/always"]["correct"],rows[f"{method}/difference/always"]["correct"]]
 off=(i-1)*0.065
 axes[0].plot(np.arange(3)+off,y,ls="",marker=marker,color=color,label=label,ms=6.8)
 for j,tool in enumerate(["value","difference"]):
    r=rows[f"{method}/{tool}/unresolved"]
    pos=j*3.8+i
    axes[1].bar(pos,r["helpful_look"],width=.7,color=color)
    axes[1].bar(pos,-r["harmful_look"],width=.7,color=color,alpha=.40)
axes[0].set_xticks(range(3),["Initial interval","Exact value","Signed difference"])
axes[0].set_ylabel("Correct answers out of 24")
axes[0].set_ylim(-.4,25.2);axes[0].set_yticks(range(0,25,4))
axes[0].set_title("Read on every case")
axes[1].set_xticks([1,4.8],["Exact value","Signed difference"]);axes[1].set_ylabel("Corrected (+) / harmed (−) cases")
axes[1].set_title("Read on 12 unresolved cases")
axes[1].axhline(0,color="#444444",linewidth=.8)
for ax in axes:
 ax.set_axisbelow(True);ax.grid(axis="y",alpha=.24);ax.spines[['top','right']].set_visible(False)
fig.legend(*axes[0].get_legend_handles_labels(),loc="lower center",ncol=3,frameon=False)
fig.subplots_adjust(left=.07,right=.985,bottom=.25,top=.88,wspace=.3)
fig.savefig(out,dpi=155,bbox_inches="tight",metadata={"Software":"Matplotlib"})
plt.close(fig)
