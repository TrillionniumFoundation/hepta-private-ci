"""Export exact benchmark operator curves; no generated/illustrative data."""
from dataclasses import replace
from pathlib import Path
import importlib.util
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("_plot_qvi", HERE/"new_free_boundary/model.py")
qvi = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = qvi
spec.loader.exec_module(qvi)


def main():
    base = qvi.Solution()
    k = base.kappa
    y = np.linspace(-.35, 3., 1200)
    h = np.exp(-np.maximum(y, 0.))
    call = np.maximum(y, 0.) + np.expm1(-np.maximum(y, 0.))
    risk = 2*h-h*h
    cp = 1-h
    jp = np.where(y > 0., -h, 0.)
    rp = np.where(y > 0., -2*h*(1-h), 0.)
    costs = np.geomspace(.002, 2., 200)
    solves = [qvi.Solution(replace(base.contract, reset_cost=float(c))) for c in costs]
    boundaries = np.array([s.boundary for s in solves])
    rates = np.array([1/(s.contract.delay+s.gap/(-s.contract.drift)) for s in solves])
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig, axs = plt.subplots(2,2,figsize=(11.8,7.3),layout="constrained")
    ax=axs[0,0]
    ax.plot(y,call,label=r"Call advantage $Cr\kappa/q$",color="#2563eb")
    ax.plot(y,h,"--",label=r"Pure events $J/J(b)$",color="#a16207")
    ax.plot(y,risk,label=r"Smooth risk $R/R(b)$",color="#dc2626")
    ax.axvline(0,color="#94a3b8",lw=.8)
    ax.set(xlabel=r"Scaled safety margin $\kappa(x-b)$",ylabel="Normalized value",title="A. Two C1 channels; events remain distinct")
    ax.legend(fontsize=9)
    ax=axs[0,1]
    ax.plot(y,cp,label="Call derivative",color="#2563eb")
    ax.plot(y,jp,"--",label="Pure-event derivative",color="#a16207")
    ax.plot(y,rp,label="Smooth-risk derivative",color="#dc2626")
    ax.scatter([0],[0],s=20,color="#64748b",zorder=4)
    ax.axvline(0,color="#94a3b8",lw=.8)
    ax.set(xlabel=r"Scaled safety margin $\kappa(x-b)$",ylabel="Derivative w.r.t. scaled margin",title="B. Smooth fit requires the added risk source")
    ax.legend(fontsize=9)
    ax=axs[1,0]
    ax.semilogx(costs,boundaries,color="#7c3aed",lw=2)
    ax.axhline(base.contract.reset_level,color="#94a3b8",ls="--",label="Fixed reset level a")
    ax.set(xlabel="Reset cost c",ylabel="Optimal boundary b(c)",title="C. Boundary solved by the reset QVI")
    ax.legend(fontsize=9)
    ax=axs[1,1]
    ax.semilogx(costs,rates,color="#0891b2",lw=2)
    ax.set(xlabel="Reset cost c",ylabel="Long-run event rate (inverse time)",title="D. Exact renewal rate for negative drift")
    fig.suptitle("Hepta: an exact same-generator reset benchmark",fontsize=15)
    fig.savefig(HERE/"HCSN_operator_contract.png",dpi=170)
    fig.savefig(HERE/"HCSN_operator_contract.svg")
    np.savez_compressed(HERE/"operator_plot_data.npz",scaled_margin=y,call=call,pure_event=h,smooth_risk=risk,
                        reset_cost=costs,boundary=boundaries,event_rate=rates)
    print({"boundary":base.boundary,"reset_gap":base.gap,"kappa":k,"png":str(HERE/"HCSN_operator_contract.png")})


if __name__=="__main__":
    main()
