from pathlib import Path
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def draw(input_path, fit, output):
    cert=json.loads(input_path.read_bytes())["fit"]
    model=json.loads(fit.read_bytes())
    p=np.asarray(model["bit_prob"])
    z=np.asarray(model["child"])
    budgets=np.linspace(130,145,601)
    affordable=(budgets-130)/15
    shared=np.minimum(1,affordable/p[0])
    policies={"Feedback":(shared,0*shared),"Robust cost":(affordable,0*shared),
              "Fixed mix":(affordable,affordable)}
    colors={"Feedback":"#155e75","Robust cost":"#b45309","Fixed mix":"#536273"}
    styles={"Feedback":"-","Robust cost":"--","Fixed mix":":"}
    fig,axes=plt.subplots(1,2,figsize=(9,3.75),layout="constrained")
    ax,bx=axes
    for name,(x,y) in policies.items():
        zz=z[:,4,None]+np.stack([x,y])*(z[:,0,None]-z[:,4,None])
        q=(p[:,None]*zz/(1+zz/4)).sum(axis=0)
        utility=(1+q/8)/q
        ax.plot(budgets,utility-utility[0],label=name,color=colors[name],ls=styles[name],lw=2.3)
        side=130+15*np.maximum(x,y)
        bx.plot(budgets,side-budgets,label=name,color=colors[name],ls=styles[name],lw=2.3)
        check=next(r for r in cert["table"] if r["budget"]=="134")
        key={"Feedback":"feedback","Robust cost":"robust_cost","Fixed mix":"static"}[name]
        assert abs(utility[np.argmin(abs(budgets-134))]-check[key]["U"])<2e-14
    ax.axhline(0,color="#16191e",lw=1.6,label="TEST optimum (either class)")
    ax.set_title("FIT utility from extra budget",loc="left",fontweight="bold")
    bx.set_title("Exposure to event-frequency shift",loc="left",fontweight="bold")
    ax.set_ylabel("Recursive utility gain over budget 130")
    bx.set_ylabel("Worst expected cost minus budget")
    for a in axes:
        a.set_xlim(130,145)
        a.set_xlabel("Expected service-credit budget")
        a.grid(axis="y",alpha=.2)
        a.spines[["top","right"]].set_visible(False)
        a.set_xticks([130,134,138,141.25,145],["130","134","138","141.25","145"])
    ax.axvline(141.25,lw=.8,color="#848484",alpha=.55)
    ax.ticklabel_format(axis="y",style="plain",useOffset=False)
    ax.legend(fontsize=8,frameon=False)
    bx.annotate("Nominal feedback at budget 134",xy=(134,4/3),xytext=(131,3.0),
                arrowprops=dict(arrowstyle="->",color=colors["Feedback"]),color=colors["Feedback"],fontsize=8)
    fig.savefig(output,dpi=180,facecolor="white")
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("input",type=Path)
    p.add_argument("fit",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    draw(a.input,a.fit,a.output)
