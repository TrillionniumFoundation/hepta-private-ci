"""Plot physical equilibria, measured cycles and two initial histories at identical DC."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from dc_wall import DC


def main(pricer,target):
    folder=Path(__file__).resolve().parent
    experiment=json.loads((folder/"dc_wall.json").read_text())
    returns=json.loads((folder/"dc_return.json").read_text())
    cell=DC(pricer)
    plt.rcParams.update({"svg.fonttype":"none","svg.hashsalt":"hcsn-drive-037661","font.size":9})
    fig,axes=plt.subplots(1,2,figsize=(9.8,3.75),layout="constrained")
    ax=axes[0]
    I=np.linspace(62,137,500)
    eq=np.array([cell.eq(i,cell.lam)[0][0] for i in I])
    trace=np.array([cell.eq(i,cell.lam)[1] for i in I])
    ax.plot(I,np.where(trace<0,eq,np.nan),color="#35628c",label="stable equilibrium")
    ax.plot(I,np.where(trace>=0,eq,np.nan),"--",color="#35628c",label="unstable equilibrium")
    points=[(q["pA"],q["min_pressure"],q["max_pressure"]) for q in experiment["periodic_wall_crossings"]]
    points.extend((q["pA"],q["u_min"],q["u_max"]) for q in returns["cycle_folds"])
    for i,lo,hi in sorted(points):
        ax.plot([i,i],[lo,hi],lw=1.15,color="#b94c34")
        ax.scatter([i,i],[lo,hi],color="#b94c34",s=10)
    ax.plot([],[],color="#b94c34",marker="o",ms=3,label="sampled cycle extrema")
    x1,x2=[p["pA"] for p in experiment["trace_zero"]]
    y1,y2=[p["pA"] for p in returns["cycle_folds"]]
    ax.axvspan(y1,x1,color="#aa8652",alpha=.19)
    ax.axvspan(x2,y2,color="#aa8652",alpha=.19)
    ax.axhline(0,color="#51565b",lw=.8,ls=":")
    ax.set(xlabel="Constant injected current (pA)",ylabel="Pressure u",title="Equilibrium and crossing cycles")
    I=80.
    eq=cell.eq(I,cell.lam)[0]
    _,source=cell.classify(experiment["wall_equilibrium_pA"],[cell.u0,0.],T=220.,tolerant=True)
    for ini,label,col in ((eq+[1e-5,0],"near-rest history","#35628c"),
                         (source.y_events[0][-1],"previously oscillating","#b94c34")):
        # Resolve the state after transients, then plot an equally long window for both histories.
        begin=cell.solve(I,cell.lam,ini,180.,tolerant=True).y[:,-1]
        curve=cell.solve(I,cell.lam,begin,50.)
        axes[1].plot(curve.t*cell.ms,curve.y[0],color=col,label=label,lw=1.6)
    axes[1].axhline(0,color="#51565b",lw=.8,ls=":",label="physical wall")
    axes[1].set(xlabel="Time after preparation (ms)",ylabel="Pressure u",title="Different histories, same 80 pA")
    for ax in axes:
        ax.legend(frameon=False,fontsize=8,loc="upper left")
        ax.spines[["right","top"]].set_visible(False)
        ax.grid(alpha=.12)
    fig.savefig(target,metadata={"Date":None})


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("pricer",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    main(args.pricer,args.target)
