"""Plot retained CTMC / R4 point comparisons; no model or reference evaluation."""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS","1")
os.environ.setdefault("OMP_NUM_THREADS","1")
os.environ.setdefault("MPLCONFIGDIR",str(__import__("pathlib").Path(__file__).parent/".mplconfig"))
import hashlib
import json
from pathlib import Path
import resource
import time
from fractions import Fraction
started=time.perf_counter()
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
resource.setrlimit(resource.RLIMIT_CPU,(30,35))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
ROOT=Path(__file__).resolve().parent
data_path=ROOT/"CHECKPOINTS_36.json"
expected="5298ddf579a9b78ade6ace9ab75b6dc6852b2032213aeb95e572bad140c84e68"
raw=data_path.read_bytes()
assert hashlib.sha256(raw).hexdigest()==expected
data=json.loads(raw)
rows=data["checkpoints"]
assert len(rows)==36 and len({(r["case"],r["time"]) for r in rows})==36
assert all(r["ctmc_original_point_gate"] and r["ctmc_true_error_strictly_below_r4_saved_error"] for r in rows)
colors={"-1/5":"#0072B2","0":"#D55E00","1/5":"#009E73"}
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"ps.fonttype":42})
fig,axes=plt.subplots(2,2,figsize=(11.4,8.4),sharex=True,sharey=True)
for row,grid in enumerate(("coarse","fine")):
    for col,initial in enumerate(("fresh","mixed")):
        ax=axes[row,col]
        part=[p for p in rows if p["grid"]==grid and p["initial"]==initial]
        assert len(part)==9
        for mu,color in colors.items():
            points=sorted((p for p in part if p["mu"]==mu),key=lambda p:Fraction(p["time"]))
            assert len(points)==3
            x=[float(Fraction(p["time"])) for p in points]
            old=[float(p["r4_saved_error_upper_decimal"]) for p in points]
            new=[float(p["ctmc_true_error_upper_decimal"]) for p in points]
            ax.plot(x,old,"--",color=color,marker="o",mfc="white",lw=1.6,ms=5,alpha=.85)
            ax.plot(x,new,"-",color=color,marker="s",lw=2.0,ms=4.5)
            for p,t,e in zip(points,x,old):
                if not p["r4_original_split_gate"]:
                    ax.scatter([t],[e],marker="x",s=64,color="#393939",lw=1.25,zorder=4)
        ax.set_title(grid.title()+" grid / "+initial+" initial state",loc="left",fontsize=11,pad=9)
        ax.set_yscale("log")
        ax.set_ylim(1e-5,3.5e-2)
        ax.set_xlim(.13,1.27)
        ax.set_xticks((.2,.6,1.2),("0.2","0.6","1.2"))
        ax.grid(axis="y",which="major",color="#DDE2E6",lw=.7)
        if col==0: ax.set_ylabel("Absolute count error upper bound")
        if row==1: ax.set_xlabel("Physical time")
handles=[Line2D([0],[0],color=c,lw=2,label="drift "+m) for m,c in (("-0.2",colors["-1/5"]),("0",colors["0"]),("+0.2",colors["1/5"]))]
handles.extend([Line2D([0],[0],color="#444444",lw=1.6,ls="--",marker="o",mfc="white",label="R4 saved binary64 error"),
                Line2D([0],[0],color="#444444",lw=2,marker="s",label="CTMC finite-model error"),
                Line2D([0],[0],color="#393939",lw=0,marker="x",label="R4 original split gate failed")])
fig.suptitle("HCSN state representation: 36 fixed-point comparisons",x=.075,ha="left",fontsize=16,weight="bold",y=.985)
fig.text(.075,.937,"Same saved Brownian references; all 36 CTMC upper bounds are below the corresponding R4 lower bounds.",fontsize=10,color="#333333")
fig.legend(handles=handles,loc="upper left",bbox_to_anchor=(.066,.918),ncol=3,frameon=False,fontsize=9.2,columnspacing=1.5)
fig.subplots_adjust(left=.085,right=.975,top=.795,bottom=.16,hspace=.29,wspace=.15)
fig.text(.085,.089,"Maximum point error upper bound   |   coarse: R4 0.0199483  →  CTMC 0.00816059",fontsize=10)
fig.text(.085,.063,"                                                    fine: R4 0.0125025  →  CTMC 0.00143437",fontsize=10)
fig.text(.085,.029,"Crosses mark failed R4 split bounds, not the plotted point errors. Global spatial weak-error control remains open.",fontsize=8.6,color="#555555")
outputs=[]
for name in ("HCSN_CTMC_R4_Point_Comparison.png","HCSN_CTMC_R4_Point_Comparison.pdf"):
    path=ROOT/name
    if path.exists(): raise FileExistsError(str(path))
    fig.savefig(path,dpi=200,facecolor="white",metadata={"Creator":"Hepta HCSN retained-data plot"})
    content=path.read_bytes()
    outputs.append({"path":name,"bytes":len(content),"sha256":hashlib.sha256(content).hexdigest()})
plt.close(fig)
summary={}
for grid in ("coarse","fine"):
    points=[p for p in rows if p["grid"]==grid]
    exact=lambda p,key: Fraction(p[key])
    ratios=[exact(p,"r4_saved_error_lower_decimal")/exact(p,"ctmc_true_error_upper_decimal") for p in points]
    summary[grid]={"points":len(points),"original_r4_split_failures":sum(not p["r4_original_split_gate"] for p in points),
        "ctmc_point_passes":sum(p["ctmc_original_point_gate"] for p in points),
        "strict_error_improvements":sum(p["ctmc_true_error_strictly_below_r4_saved_error"] for p in points),
        "ctmc_max_error_upper":str(max(exact(p,"ctmc_true_error_upper_decimal") for p in points)),
        "r4_max_saved_error_upper":str(max(exact(p,"r4_saved_error_upper_decimal") for p in points)),
        "display_only_minimum_improvement_ratio":float(min(ratios)),
        "display_only_maximum_improvement_ratio":float(max(ratios))}
receipt={"schema":"hepta.hcsn.retained-point-comparison-plot.v1","input_sha256":expected,"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "science_execution_id":data["science_execution_id"],"ctmc_result_sha256":data["scientific_result_sha256"],"r4_result_sha256":data["r4_result_sha256"],
    "new_model_evaluations":0,"new_reference_evaluations":0,"new_optimizations":0,"original_r4_acceptance":False,"global_spatial_weak_bound_available":False,
    "summary":summary,"artifacts":outputs,"matplotlib_version":matplotlib.__version__,"affinity":sorted(os.sched_getaffinity(0)),
    "seconds":time.perf_counter()-started,"peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
(ROOT/"ARTIFACTS.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
print(json.dumps(receipt))
