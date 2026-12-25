from pathlib import Path
import json,hashlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
ROOT=Path(__file__).resolve().parent
data=json.loads((ROOT/"fixed177_plot_data.json").read_text())
order=["old33_old","old33_train","old33_validation","fresh5_exposed16_iid","fresh5_exposed16_ood","exposed128_iid","exposed128_ood"]
labels=["Old base (n=1)","Old training (n=16)","Old validation (n=16)","Exposed-16 IID (n=8)","Exposed-16 OOD (n=8)","Exposed-128 IID (n=64)","Exposed-128 OOD (n=64)"]
styles={"independent":("o",-0.13),"learned":("D",0.13)}
colors={"native_final_minus_reference_r3":"#127f89","adam_final_minus_reference_r3":"#b85227"}
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"svg.hashsalt":"wsp601614-fixed177-display-v1"})
fig,axes=plt.subplots(1,2,figsize=(13.4,6.2),sharey=True,gridspec_kw={"wspace":0.31})
for ax,arm,title,xlim in zip(axes,list(colors),["Direct edit: one native sweep","Training: fixed 1,000-step Adam"],[(-0.0065,0.0085),(-0.190,0.016)]):
    ax.axvline(0,color="#7a8691",lw=1,zorder=1)
    for law,(marker,offset) in styles.items():
        subset=[next(r for r in data if r["stratum"]==s and r["arm"]==arm and r["law"]==law) for s in order]
        ys=[i+offset for i in range(7)]
        xs=[r["mean_delta_approx"] for r in subset]
        ax.scatter(xs,ys,c=colors[arm],marker=marker,s=49,edgecolors="white",linewidths=.6,label=law,zorder=3)
    ax.set_xlim(*xlim)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.set_title(title,loc="left",fontweight="bold",pad=17)
    ax.set_xlabel("Mean root-value difference from R3")
    ax.set_yticks(range(7),labels)
    ax.grid(axis="y",color="#e9edf0",zorder=0)
    ax.spines[["top","right","left"]].set_visible(False)
    ax.tick_params(axis="y",length=0)
    ax.legend(frameon=False,loc="lower left",fontsize=10)
axes[0].invert_yaxis()
axes[0].ticklabel_format(axis="x",style="plain",useOffset=False)
fig.suptitle("Fixed 177-world comparison: gains coexist with protection failures",x=.06,y=.98,ha="left",fontweight="bold",fontsize=16)
fig.text(.06,.895,"Both evaluation laws are shown separately; all worlds were already exposed. Horizontal scales differ.",fontsize=11,color="#3d4b56")
fig.text(.06,.06,"Values are model units, not trading profit. Means are within each stratum; no pooling or confidence intervals.\nDirect edit and Adam both failed the full acceptance gates. This figure only formats saved exact rational results.",fontsize=10,color="#3d4b56")
fig.subplots_adjust(left=.195,right=.97,top=.80,bottom=.22)
for suffix in [".png",".svg"]:
    p=ROOT/("Hepta_Fixed177_Stratum_Quality_20261220"+suffix)
    fig.savefig(p,dpi=180,facecolor="white",metadata={"Creator":"Hepta fixed177 saved-result display","Date":None} if suffix==".svg" else {"Software":"Hepta fixed177 saved-result display"})
plt.close(fig)
print(json.dumps([{"path":str(p),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(ROOT.glob("Hepta_Fixed177_Stratum_Quality_20261220.*"))]))
