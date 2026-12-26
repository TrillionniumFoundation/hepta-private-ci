"""Reproducible continuum rate and mesh diagnostics; every plotted value is saved."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from rate import ContinuousRate


def run():
    here=Path(__file__).resolve().parent
    checks=json.loads((here/"CHECKS.json").read_text())
    data={"activation":[],"density":[],"mesh":[],"finite_top":[]}
    inputs=np.linspace(0,1,121)
    for top in [.8,1.6]:
        op=ContinuousRate(top=top,order=96)
        rates=[op.evaluate(np.array([i,.4,.7]))["rate"] for i in inputs]
        x=np.linspace(0,top,401)
        data["activation"].append(dict(top=top,input=inputs.tolist(),rate=rates))
        data["density"].append(dict(top=top,x=x.tolist(),density=op.density(x,np.array([.52,.4,.7])).tolist()))
    example=next(r for r in checks["rows"] if r["top"]==.8 and r["parameters"]==[.52,.4,.7])
    for name in ["original","corrected"]:
        data["mesh"].append(dict(scheme=name,spacing=[m[name]["spacing"] for m in example["meshes"]],
            relative_error=[abs(m[name]["relative_mean_error"]) for m in example["meshes"]]))
    for theta in checks["protocol"]["parameters"]:
        selected=[r for r in checks["rows"] if r["parameters"]==theta]
        data["finite_top"].append(dict(parameters=theta,top=[r["top"] for r in selected],rate=[r["rate"] for r in selected]))
    (here/"PLOT_DATA.json").write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig,axes=plt.subplots(2,2,figsize=(10.5,7.2),layout="constrained")
    colors=["#176B9F","#D36B2D"]
    for row,color in zip(data["activation"],colors):
        axes[0,0].plot(row["input"],row["rate"],label=f"L = {row['top']}",color=color,lw=2)
    axes[0,0].set(xlabel="Input drift I",ylabel="Stationary event flux",title="A  Smooth first-passage rate")
    axes[0,0].legend(frameon=False)
    for row,color in zip(data["density"],colors):
        axes[0,1].plot(row["x"],row["density"],label=f"L = {row['top']}",color=color,lw=2)
    axes[0,1].axvline(.3,color="#777777",ls=":",lw=1,label="reset a")
    axes[0,1].set(xlabel="Distance from trigger",ylabel="Stationary density",title="B  Normalized reset law")
    axes[0,1].legend(frameon=False)
    for row,color in zip(data["mesh"],colors):
        label="Original top self-loop" if row["scheme"]=="original" else "Top half-cell correction"
        axes[1,0].loglog(row["spacing"],row["relative_error"],"o-",label=label,color=color,lw=2)
    axes[1,0].set(xlabel="Grid spacing h",ylabel="Relative MFPT error",title="C  Finite-grid reflection bias")
    axes[1,0].legend(frameon=False)
    for row in data["finite_top"]:
        i,k,r=row["parameters"]
        axes[1,1].semilogy(row["top"],row["rate"],"o-",label=f"I={i}, κ={k}, ρ={r}")
    axes[1,1].set(xlabel="Reflecting top L",ylabel="Stationary event flux",title="D  Finite-top sensitivity")
    axes[1,1].legend(frameon=False,fontsize=8)
    for ax in axes.ravel():
        ax.grid(alpha=.18)
    fig.suptitle("Continuous Call/Put reset neuron: flux, boundary and discretization",fontsize=14)
    fig.savefig(here/"CONTINUOUS_DIAGNOSTICS.png",dpi=190)
    fig.savefig(here/"CONTINUOUS_DIAGNOSTICS.svg")


if __name__=="__main__":
    run()
