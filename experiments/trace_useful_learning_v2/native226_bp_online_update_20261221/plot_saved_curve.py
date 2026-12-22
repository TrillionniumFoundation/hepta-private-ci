from pathlib import Path
import json,hashlib,os
root=Path(__file__).resolve().parent
os.environ["MPLCONFIGDIR"]=str(root/"mplconfig")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
d=json.loads((root/"CURVE_SOURCE.json").read_text())
plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,"axes.labelsize":11,"font.size":10,"svg.hashsalt":"native226-fixed-endpoint-v1"})
fig,ax=plt.subplots(figsize=(9.6,5.4),dpi=160)
x=[r["step"] for r in d["curve"]];y=[r["ce"] for r in d["curve"]]
ax.plot(x,y,color="#1d526b",lw=2.6,label="BP: fixed 24 updates",zorder=3)
ax.scatter([0,24],[y[0],y[-1]],s=40,color="#1d526b",zorder=4)
ax.axhline(d["direct_ce"],color="#b56c23",linestyle=(0,(5,3)),lw=1.8,label="Existing direct edit (different objective)")
ax.annotate(f"{y[0]:.6f}",(0,y[0]),xytext=(8,-24),textcoords="offset points",color="#1d526b",bbox={"facecolor":"white","edgecolor":"none","pad":1.6})
ax.annotate(f"{y[-1]:.6f}",(24,y[-1]),xytext=(-64,14),textcoords="offset points",color="#1d526b",bbox={"facecolor":"white","edgecolor":"none","pad":1.6})
ax.text(0.65,d["direct_ce"]+0.0007,f"Direct: {d['direct_ce']:.6f}",color="#9b5918",fontsize=10)
ax.set(xlim=(-0.5,24.5),ylim=(0.9245,0.9515),xlabel="Completed BP updates",ylabel="Mean task cross-entropy")
ax.set_xticks([0,4,8,12,16,20,24]);ax.grid(axis="y",color="#d8e0e5",alpha=.6)
ax.set_title("A fixed endpoint comparison on the saved training panel",loc="left",pad=14,fontweight="bold",fontsize=14)
ax.legend(loc="upper right",frameon=False,fontsize=9)
fig.text(.1,.075,"Same 32 previously exposed samples; all models remain at 21/32 correct.",fontsize=10,color="#3f4c56")
fig.text(.1,.04,"226 parameters, 92 trainable coordinates. No fresh test data; no speed comparison in this figure.",fontsize=9,color="#59636b")
fig.subplots_adjust(left=.1,right=.97,top=.88,bottom=.20)
for ext in ("png","svg"):
    metadata={"Title":"Native226 fixed endpoint comparison"}
    if ext=="svg":metadata["Date"]=None
    fig.savefig(root/("NATIVE226_FIXED_ENDPOINT."+ext),dpi=160,metadata=metadata)
plt.close(fig)
print(json.dumps([{"file":p.name,"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in [root/"NATIVE226_FIXED_ENDPOINT.png",root/"NATIVE226_FIXED_ENDPOINT.svg"]]))

