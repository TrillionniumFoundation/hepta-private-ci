"""Plot retained pulse-probe arrays; no ODE solve or fitting."""
import hashlib,json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
HERE=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
assert sha(HERE/"PROBE.json")=="77f85f2d8981d2200b26547143d2cbef81325aa5d780dacfd20f3f865f9f1350"
assert sha(HERE/"PROBE.npz")=="758b3c3e2a511fc21d267b9b38e9ddaaad08db800a5aa7cdde48962be98aa00a"
report=json.loads((HERE/"PROBE.json").read_text())
arrays=np.load(HERE/"PROBE.npz",allow_pickle=False)
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none"})
fig,axes=plt.subplots(2,2,figsize=(11,7.5),layout="constrained")
colors=["#176B96","#D47732","#7355A2"]
for color,excess in zip(colors,report["spec"]["excess"]):
 rows=[r for r in report["cases"] if r["excess"]==excess]
 axes[0,0].plot([r["epsilon"] for r in rows],[r["cycles"][0]["section"]["period"] for r in rows],"o-",color=color,label=rf"$B-B_c={excess:g}$")
axes[0,0].set(xscale="log",xlabel=r"Recovery rate $\epsilon$",ylabel="Period (model time)",title="a  All nine fixed regimes")
axes[0,0].legend(frameon=False)
row=report["cases"][8];cycle=row["cycles"][0];prefix=cycle["tensor_prefix"]
t=arrays[prefix+"_time"];z=arrays[prefix+"_state"];channels=arrays[prefix+"_channels"];phase=t/t[-1]
boundary=-.5
axes[0,1].plot(phase,z[:,0],color=colors[0],label="Position x")
axes[0,1].axhline(boundary,color="#555555",ls="--",lw=1,label="Boundary b")
axes[0,1].fill_between(phase,z[:,0],boundary,where=z[:,0]<=boundary,color="#DDE9F1",alpha=.7)
axes[0,1].set(xlabel="Fraction of one cycle",ylabel="State",title="b  Continuous boundary crossing")
axes[0,1].legend(frameon=False)
axes[1,0].plot(phase,channels[:,0],color=colors[0],label="Call")
axes[1,0].plot(phase,channels[:,1],color=colors[1],label="Risk")
axes[1,0].set(xlabel="Fraction of one cycle",ylabel="Channel value",title="c  Smooth threshold channels")
axes[1,0].legend(frameon=False)
axes[1,1].plot(z[:,0],z[:,1],color=colors[2])
axes[1,1].axvline(boundary,color="#555555",ls="--",lw=1)
axes[1,1].scatter(z[0,0],z[0,1],s=28,color=colors[2],zorder=3,label="Section return")
axes[1,1].set(xlabel="Position x",ylabel="Recovery v",title="d  Stable periodic orbit")
axes[1,1].legend(frameon=False)
for ax in axes.flat:ax.grid(alpha=.16)
fig.suptitle(r"Continuous threshold flow: fixed grid corner $\epsilon=0.01,\ B-B_c=2$"+"\nPanels b-d: one retained cycle; no biological spike or task-quality claim",fontsize=13)
fig.savefig(HERE/"pulse_regimes.png",dpi=180)
fig.savefig(HERE/"pulse_regimes.svg")
descriptors=[]
for row in report["cases"]:
 c=row["cycles"][0];p=c["tensor_prefix"];tt=arrays[p+"_time"];cc=arrays[p+"_channels"]
 descriptors.append(dict(epsilon=row["epsilon"],excess=row["excess"],call_zero_fraction=float(np.trapezoid((cc[:,0]==0).astype(float),tt)/tt[-1]),call_max=float(cc[:,0].max()),risk_min=float(cc[:,1].min()),risk_max=float(cc[:,1].max())))
manifest=dict(schema="hepta.hcsn.phase-pulse-figure.v1",source_inputs={n:sha(HERE/n) for n in ("PROBE.json","PROBE.npz","plot_probe.py")},files={n:dict(bytes=(HERE/n).stat().st_size,sha256=sha(HERE/n)) for n in ("pulse_regimes.png","pulse_regimes.svg")},display_case_rule="last corner of predeclared epsilon/excess grid, case 8; not selected by quality",additional_descriptors=descriptors,work=dict(ode_solves=0,parameter_updates=0,real_data_reads=0))
(HERE/"FIGURE_MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
print(json.dumps(manifest))
