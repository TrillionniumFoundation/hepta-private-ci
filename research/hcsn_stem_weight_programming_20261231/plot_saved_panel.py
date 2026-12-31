"""Plot saved recovery results without executing a model or creating samples."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

GROUPS = ("static_iid","markov_iid","forced_iid","static_long_shift","markov_high_hazard","double_switch")
LABELS = ("Static","Markov","Forced\nswitch","Long\nstatic","High\nhazard","Double\nswitch")
NAMES = ("hcsn_fast","numeric_base","numeric_h25")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = json.loads(Path(args.result).read_text())
    counts, denominator = result["counts_by_family"], result["denominator_per_family"]
    colors = ("#596878","#2166ac","#dd7f25")
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig,(a,b) = plt.subplots(1,2,figsize=(13.5,5.8),gridspec_kw={"width_ratios":[1.15,1]})
    x=np.arange(6)
    for index,(name,color,label) in enumerate(zip(NAMES,colors,("Existing HCSN fast","Direct numeric base","Direct hazard edit"))):
        a.bar(x+(index-1)*.25,[100*counts[g][name]/denominator for g in GROUPS],width=.24,color=color,label=label)
    a.set_xticks(x,LABELS);a.set_ylim(0,105)
    a.set_ylabel("Correct terminal decisions (%)")
    a.set_title("A  Same observations, 256 episodes per family",loc="left",weight="bold",fontsize=11)
    for index,(name,color) in enumerate(zip(NAMES[1:],colors[1:])):
        b.bar(x+(index-.5)*.32,[result["changes_pp_vs_hcsn_fast"][name][g] for g in GROUPS],width=.31,color=color)
    for i,g in enumerate(GROUPS):
        value=5 if g.startswith("static") else -2
        b.plot([i-.39,i+.39],[value,value],"k--",linewidth=1.5)
    b.axhline(0,color="#777777",linewidth=.6)
    b.set_xticks(x,LABELS);b.set_ylim(-8,33)
    b.set_ylabel("Change versus existing HCSN fast (pp)")
    b.set_title("B  Both proposals fail the frozen family gates",loc="left",weight="bold",fontsize=11)
    b.text(.02,.96,"Dashed: +5 pp static / -2 pp switching minimum",transform=b.transAxes,fontsize=8.5,va="top")
    for axis in (a,b):
        axis.grid(axis="y",alpha=.18);axis.set_axisbelow(True)
    fig.suptitle("Directly authored weights: gains and retention failures",weight="bold",y=.985)
    handles,labels=a.get_legend_handles_labels()
    fig.legend(handles,labels,loc="upper center",bbox_to_anchor=(.5,.94),ncol=3,frameon=False,fontsize=10)
    fig.text(.5,.015,"768 independent seed pairs; mirrored episodes are dependent. Recovery repeats the original panel, adding zero samples.\n"
             "The numeric base agrees with the existing unknown-Bayes bank on every terminal decision. No candidate was adopted.",
             ha="center",fontsize=9)
    fig.tight_layout(rect=(0,.08,1,.88))
    destination=Path(args.output)
    if destination.exists():raise FileExistsError(destination)
    fig.savefig(destination,dpi=160)
    print(str(destination))


if __name__=="__main__":
    main()
