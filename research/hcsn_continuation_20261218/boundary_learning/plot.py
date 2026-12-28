"""Plot the completed frozen panel; no integration, fitting or selection."""
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE=Path(__file__).resolve().parent


def main():
    summary=json.loads((HERE/"run_v1/summary.json").read_text())
    raw=json.loads(gzip.decompress((HERE/"run_v1/raw_data.json.gz").read_bytes()))
    fig,axes=plt.subplots(2,2,figsize=(11.5,7.7),constrained_layout=True)
    colors={.02:"#cc7a2b",.01:"#176c9f"}
    for ax,metric,title in zip(axes[0],["weight_max_error","gain_max_error"],
        ["Feedback weight identification","Regenerative gain identification"]):
        for step in (.02,.01):
            medians=[]
            for ix,noise in enumerate((0.,1e-8,1e-7)):
                values=[f[metric] for f in summary["fits"] if f["measurement_step"]==step and f["boundary_noise_std"]==noise]
                offset=-.08 if step==.02 else .08
                jitter=np.linspace(-.025,.025,len(values)) if len(values)>1 else np.array([0.])
                ax.scatter(ix+offset+jitter,values,color=colors[step],s=34,zorder=3)
                medians.append(np.median(values))
            ax.plot(np.arange(3)+offset,medians,color=colors[step],label=f"sample step {step}",alpha=.7)
        ax.set(yscale="log",xticks=[0,1,2],xticklabels=["0","1e-8","1e-7"],
            xlabel="Boundary measurement noise SD",ylabel="Maximum parameter absolute error",title=title)
        ax.grid(axis="y",alpha=.22);ax.legend(frameon=False,fontsize=9)
    ts=np.asarray(raw["times"]);forecast_times=ts[ts>=2]
    for case,ax in enumerate(axes[1]):
        truth=np.asarray(next(r["truth"]["boundary"] for r in raw["holdout"] if r["case"]==case and "truth" in r))[ts>=2]
        styles=[("0.01:0.0:0","fitted","Clean learned graph","#176c9f"),
            ("0.01:1e-08:301","fitted","Noisy learned graph","#b43f49"),
            ("0.01:0.0:0","zero_edges","Zero-edge control","#777777")]
        for key,label,caption,color in styles:
            item=next(r for r in raw["holdout"] if r["case"]==case and r.get("training_fit")==key and r.get("label")==label)
            error=np.sqrt(np.mean((np.asarray(item["prediction"]["boundary"])-truth)**2,axis=1))
            ax.semilogy(forecast_times,error,label=caption,color=color,linewidth=1.7)
        ax.set(title=f"New initial condition {case+1}: free forecast",xlabel="Time (prefix available through t=2)",ylabel="Boundary RMSE across three neurons")
        ax.grid(alpha=.2);ax.legend(frameon=False,fontsize=8)
    fig.suptitle("Boundary-only identification on a declared monotone chart",fontsize=15)
    fig.savefig(HERE/"boundary_learning_results.png",dpi=180)
    fig.savefig(HERE/"boundary_learning_results.svg")


if __name__=="__main__":
    main()
