"""Draw measured continuous waveforms and phase-plane trajectories for the common-wall cell."""
import argparse
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from wall_oscillator import Cell

arg=argparse.ArgumentParser()
arg.add_argument("upstream_pricer",type=Path)
arg.add_argument("destination",type=Path)
args=arg.parse_args()
cell=Cell(args.upstream_pricer)
fig,axes=plt.subplots(1,2,figsize=(9.6,3.55),layout="constrained")
plt.rcParams["svg.fonttype"]="none"
plt.rcParams["svg.hashsalt"]="hcsn-stopping-oscillator-037661"
for gain,colour in ((.7,"#4276a4"),(1.4,"#bc4a35")):
    s=cell.evolve(gain,"dual",[.12,-.04],95.)
    label=f"a = {gain:.1f}"
    axes[0].plot(s.y[0],s.y[1],lw=1.75,color=colour,label=label)
    y=np.array([cell.field(u,"dual")[0]+1/cell.gamma for u in s.y[0]])
    axes[1].plot(s.t,y,lw=1.75,color=colour,label=label)
axes[0].axvline(0.,lw=1,ls="--",color="#535d65")
axes[0].set(xlabel="Stress u = −log(V/B)",ylabel="Recovery w",title="Phase plane")
axes[1].axhline(1/cell.gamma,lw=1,ls="--",color="#535d65",label="value at the wall")
axes[1].set(xlabel="Model time",ylabel="Continuous put P/B",title="Transmitted price")
for ax in axes:
    ax.grid(alpha=.15)
    ax.legend(frameon=False,loc="best",fontsize=8)
    ax.spines[["right","top"]].set_visible(False)
fig.savefig(args.destination,metadata={"Date":None})
