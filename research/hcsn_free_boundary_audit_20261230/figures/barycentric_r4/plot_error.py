"""Plot previously saved exact scalars; no kernel, sampler or model import."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time
import uuid
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE=Path(__file__).resolve().parent
start=time.perf_counter()
data=json.loads((HERE/"DATA.json").read_bytes())
rows=data["rows"]
assert len(rows)==36
for row in rows:
    lo,hi,bound,tol=map(F,(row["error_lower"],row["error_upper"],row["split_bound"],row["tolerance"]))
    assert 0<=lo<=hi<=bound
    assert row["passed"]==(bound<=tol)
    assert row["provably_exceeds"]==(lo>tol)
    signed=tuple(map(F,row["signed_gap"]))
    assert signed==(lo,hi)
assert sum(x["passed"] for x in rows)==21
assert sum(x["provably_exceeds"] for x in rows)==5
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,
                     "axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
colors={"coarse":"#B8730A","fine":"#1765AB"}
fig,axes=plt.subplots(2,3,figsize=(12.6,7.6),sharex=True,sharey=True)
for j,mu in enumerate(("-0.2","0","+0.2")):
    for i,initial in enumerate(("fresh","mixed")):
        ax=axes[i,j]
        for grid in ("coarse","fine"):
            selected=sorted((r for r in rows if r["case_id"]==f"mu{j}_{grid}_{initial}"),key=lambda r:F(r["time"]))
            t=[float(F(r["time"])) for r in selected]
            actual=[float((F(r["error_lower"])+F(r["error_upper"]))/2) for r in selected]
            split=[float(F(r["split_bound"])) for r in selected]
            ax.plot(t,actual,color=colors[grid],lw=2,marker="o",markersize=4)
            ax.plot(t,split,color=colors[grid],lw=1.7,ls="--",marker="s",markersize=3)
            for r,x,y in zip(selected,t,actual):
                if r["provably_exceeds"]:
                    ax.scatter([x],[y],s=75,marker="*",c="#B4232C",zorder=8)
        ax.axhline(.02,color=colors["coarse"],lw=1,ls=":",alpha=.8)
        ax.axhline(.01,color=colors["fine"],lw=1,ls=":",alpha=.8)
        ax.set_title(f"Drift {mu}  |  {initial} initial state",pad=8)
        ax.grid(axis="y",alpha=.15)
        ax.set_xticks([.2,.6,1.2])
        ax.set_ylim(0,.034)
        if j==0:
            ax.set_ylabel("Absolute count error / bound")
        if i==1:
            ax.set_xlabel("Physical time")
legend=[
 Line2D([0],[0],color=colors["coarse"],lw=2,label="42 states"),
 Line2D([0],[0],color=colors["fine"],lw=2,label="78 states"),
 Line2D([0],[0],color="#444444",marker="o",lw=2,label="Actual error interval midpoint"),
 Line2D([0],[0],color="#444444",marker="s",lw=1.5,ls="--",label="Declared split bound"),
 Line2D([0],[0],color="#444444",lw=1,ls=":",label="Original gates: 0.02 / 0.01"),
 Line2D([0],[0],color="#B4232C",marker="*",markersize=10,lw=0,label="Error lower bound exceeds gate")]
fig.suptitle("Repeated state projection: all 12 complete cases rejected",fontsize=17,fontweight="bold",y=.98)
fig.text(.5,.935,"21 of 36 split gates pass; 5 points exceed the accuracy target even at their error lower bound",
         ha="center",fontsize=11,color="#424242")
fig.legend(handles=legend,ncol=3,loc="upper center",bbox_to_anchor=(.5,.904),frameon=False,fontsize=9.5)
fig.subplots_adjust(top=.79,bottom=.12,hspace=.3,wspace=.15,left=.075,right=.98)
fig.text(.075,.035,"One frozen execution, 12 cases. Reference interval widths are below visible resolution.\n"
         "All curves use retained results at 9ce173ce; this figure adds no scientific evaluations.",
         fontsize=9,color="#555555")
artifacts=[]
for ext in ("png","pdf"):
    path=HERE/("HCSN_R4_State_Projection_Error."+ext)
    fig.savefig(path,dpi=180)
    raw=path.read_bytes()
    artifacts.append({"file":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
plt.close(fig)
receipt={"schema":"hepta.hcsn.saved-error-figure.v1","execution_id":str(uuid.uuid4()),
         "source_commit":data["source_commit"],"exact_saved_scalar_checks":36,
         "new_scientific_evaluations":0,"figures":artifacts,
         "seconds":time.perf_counter()-start}
(HERE/"ARTIFACTS.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt))

