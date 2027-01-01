"""Render analytic quantities from a fixed head; performs no model queries."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("head", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = args.head.read_bytes()
    head = json.loads(data)
    assert hashlib.sha256(data).hexdigest() == "e6c90bf0dae86c27b17aefe2d5bfec81a4a6d157d261094a68582b9ee3aa9fd6"
    belief = [Fraction(*x) for x in head["initial_domain"]["beliefs"][:7]]
    terminal = [float(max(b, 1-b)) for b in belief]
    value = [float(Fraction(x, head["value"]["denominator"])) for x in head["value"]["numerators"][:7]]
    plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":11, "axes.spines.top":False,
                         "axes.spines.right":False, "axes.titleweight":"bold"})
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.0), layout="constrained")
    ax = axes[0]
    ax.axvspan(-2.5, 2.5, color="#e3f1ea", zorder=0)
    ax.plot(range(-3,4), value, "o-", color="#127c62", lw=2.2, label="Optimal stopping value")
    ax.plot(range(-3,4), terminal, "s--", color="#64748b", lw=1.7, label="Immediate terminal value")
    ax.set(xlabel="Posterior lattice k (odds = 3^k)", ylabel="Expected net reward",
           title="Exact values at cost 1/64", xticks=range(-3,4), ylim=(.46,1.01))
    ax.annotate("393/448", xy=(0,value[3]), xytext=(.2,.815), arrowprops={"arrowstyle":"-","color":"#127c62"},color="#0a5f4b")
    ax.text(0,.98,"Observe in the five interior states",ha="center",fontsize=10,color="#0a5f4b")
    ax.text(-3,.49,"Stop 1",ha="center",fontsize=10)
    ax.text(3,.49,"Stop 0",ha="center",fontsize=10)
    ax.grid(axis="y",alpha=.2)
    ax.legend(loc="lower left",bbox_to_anchor=(.06,.15),frameon=False,fontsize=9)
    ax = axes[1]
    low, high = float(Fraction(27,2564)), float(Fraction(9,332))
    costs = np.linspace(low,high,181)
    for k,e,color in [(0,Fraction(39,7),"#127c62"),(1,Fraction(32,7),"#2563eb"),(2,Fraction(83,35),"#b66b16")]:
        ax.plot(costs, float(Fraction(27,28))-costs*float(e), color=color, lw=2, label=f"|k| = {k}")
    ax.axvline(1/64,color="#475569",ls=":",lw=1.4,label="Authored cost 1/64")
    ax.set(xlabel="Observation cost c",ylabel="Exact affine value V(c)",title="Parameter field within one policy region",xlim=(low,high))
    ax.grid(alpha=.2)
    ax.legend(frameon=False,fontsize=9)
    ax.text(.5,.02,"27/2564 ≤ c < 9/332",transform=ax.transAxes,ha="center",fontsize=11)
    fig.suptitle("HCSN binary stopping head · analytic model quantities",fontsize=15,weight="bold")
    fig.supxlabel("Static hidden state · emission accuracy 3/4 · no discount · not measured device or foundation-model performance",fontsize=9,color="#475569")
    fig.savefig(args.output,dpi=190,facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
