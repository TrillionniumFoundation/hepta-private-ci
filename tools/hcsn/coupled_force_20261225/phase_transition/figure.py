"""Save reset-dependent phase plots and every plotted mathematical value."""
import json
from pathlib import Path
import numpy as np
from check import period
from derivatives import ForceShape
from rate import ContinuousRate
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def run():
    here=Path(__file__).resolve().parent
    result=json.loads((here/"CHECKS.json").read_text())
    shape=ForceShape()
    minimum=result["minimum_location"]
    x=np.linspace(0,.8,501)
    data=dict(shape=dict(x=x.tolist(),g=shape.g(x).tolist()),deterministic=[],noise=[])
    inputs=np.linspace(.43,.50,151)
    for reset,threshold in [(.3,result["nominal_input_threshold"]),(.5,result["fold_input"])]:
        rates=[period(shape,float(i),reset,minimum)["rate"] if i<threshold else 0. for i in inputs]
        data["deterministic"].append(dict(reset=reset,input=inputs.tolist(),rate=rates,threshold=threshold))
    noise_inputs=np.linspace(.43,.52,121)
    for sigma in [.4,.2,.1]:
        model=ContinuousRate(top=.8,reset=.3,sigma=sigma,order=96)
        rates=[model.evaluate(np.array([i,.4,.7]))["rate"] for i in noise_inputs]
        data["noise"].append(dict(sigma=sigma,input=noise_inputs.tolist(),rate=rates))
    data["asymptotic"]={"fold":result["alternative_fold_asymptotic"],"half":result["half_fold_asymptotic"],
                        "endpoint":result["nominal_endpoint_increments"]}
    (here/"PLOT_DATA.json").write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig,axes=plt.subplots(2,2,figsize=(11,7.3),layout="constrained")
    axes[0,0].plot(x,shape.g(x),color="#176B9F",lw=2,label="g(x)")
    axes[0,0].axvline(.3,color="#D36B2D",ls="--",label="nominal reset .3")
    axes[0,0].axvline(.5,color="#31845C",ls="--",label="alternative reset .5")
    axes[0,0].plot(minimum,result["fold_input"],"o",color="#333333",label="unique minimum")
    axes[0,0].set(xlabel="Distance x",ylabel="Opposing drift g(x)",title="A  Reset relative to the bottleneck")
    axes[0,0].legend(frameon=False,fontsize=8)
    for row,color in zip(data["deterministic"],["#D36B2D","#31845C"]):
        axes[0,1].plot(row["input"],row["rate"],color=color,lw=2,label=f"reset {row['reset']}")
        axes[0,1].axvline(row["threshold"],color=color,ls=":",lw=1)
    axes[0,1].set(xlabel="Input drift I",ylabel="Deterministic event rate",title="B  Different silence thresholds")
    axes[0,1].legend(frameon=False)
    for key,label,color in [("fold","Full fold / square root","#31845C"),("half","Half fold / square root","#176B9F"),
                             ("endpoint","Endpoint / log increment","#D36B2D")]:
        rows=data["asymptotic"][key]
        values=[r["normalized_increment"] if key=="endpoint" else r["scaled_period"] for r in rows]
        axes[1,0].semilogx([r["epsilon"] for r in rows],values,"o-",color=color,label=label)
    axes[1,0].axhline(1,color="#555555",ls=":",lw=1)
    axes[1,0].invert_xaxis()
    axes[1,0].set(xlabel="Distance below threshold ε",ylabel="Normalized asymptotic quantity",title="C  Proven limiting scales")
    axes[1,0].legend(frameon=False,fontsize=8)
    for row in data["noise"]:
        axes[1,1].plot(row["input"],row["rate"],lw=2,label=f"σ = {row['sigma']}")
    row=data["deterministic"][0]
    axes[1,1].plot(row["input"],row["rate"],color="#333333",ls="--",label="deterministic")
    axes[1,1].axvline(result["nominal_input_threshold"],color="#555555",ls=":",lw=1)
    axes[1,1].set(xlabel="Input drift I",ylabel="Event flux, nominal reset .3",title="D  Positive noise smooths silence")
    axes[1,1].legend(frameon=False,fontsize=8)
    for ax in axes.ravel():
        ax.grid(alpha=.18)
    fig.suptitle("Call/Put reset dynamics: logarithmic and square-root thresholds",fontsize=14)
    fig.savefig(here/"PHASE_DIAGNOSTICS.png",dpi=190)
    fig.savefig(here/"PHASE_DIAGNOSTICS.svg")


if __name__=="__main__":
    run()
