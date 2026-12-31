"""Render fixed, independently checked counts; no scientific model is run."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root=Path(__file__).resolve().parent
d=json.loads((root/"RETENTION_FIGURE_DATA.json").read_text())
n=d["episodes_per_family"]
h=np.array(d["hcsn_candidate_correct"])*100/n
e=np.array(d["ewma_candidate_correct"])*100/n
hb=np.array(d["hcsn_parent_correct"])*100/n
eb=np.array(d["ewma_parent_correct"])*100/n
b=np.array(d["unknown_bayes_correct"])*100/n
gate=np.array(d["minimum_delta_pp"])
y=np.arange(6)
colors={"h":"#087F8C","e":"#BB641C","b":"#273449","gate":"#747C86","fail":"#B33B43"}
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.labelsize":10,
                     "axes.titlesize":12,"pdf.fonttype":42,"ps.fonttype":42})
fig,(left,right)=plt.subplots(1,2,figsize=(13.2,6.7),sharey=True,
                              gridspec_kw={"width_ratios":[1.25,1],"wspace":.18})
fig.subplots_adjust(left=.20,right=.98,top=.72,bottom=.18)
for ax in (left,right):
    ax.set_facecolor("#FAFBFD")
    ax.axhspan(3.55,4.45,color="#FCE7E8",zorder=0)
    ax.set_ylim(5.65,-.65)
    ax.spines[["top","right","left"]].set_visible(False)
    ax.spines["bottom"].set_color("#BBC2CA")
    ax.tick_params(axis="y",length=0)
    ax.xaxis.grid(True,color="#E5E9EE",linewidth=.8)
    ax.set_axisbelow(True)
left.axvline(0,color="#68717C",linewidth=.9)
left.barh(y-.17,h-hb,height=.28,color=colors["h"],label="HCSN + posterior")
left.barh(y+.17,e-eb,height=.28,color=colors["e"],label="EWMA + posterior")
for i,threshold in enumerate(gate):
    left.plot([threshold,threshold],[i-.38,i+.38],color=colors["gate"],linewidth=2.3)
for values,offset in ((h-hb,-.17),(e-eb,.17)):
    for i,value in enumerate(values):
        color=colors["fail"] if value<gate[i] else "#273449"
        label=(f"{value:+.2f}" if value else "0.00")
        label_x=value+.35 if value>=0 else min(value-.35,gate[i]-.45)
        left.text(label_x,i+offset,label,
                  va="center",ha="left" if value>=0 else "right",fontsize=9,color=color)
left.set_yticks(y,d["labels"])
left.set_xlim(-8,27)
left.set_xticks([-5,0,5,10,15,20,25])
left.set_xlabel("Accuracy change from frozen parent (percentage points)")
left.set_title("A  Predeclared task gates",loc="left",fontweight="bold",pad=14)
left.plot([],[],color=colors["gate"],linewidth=2.3,label="Minimum required change")
right.scatter(h,y-.17,s=46,color=colors["h"],edgecolors="white",linewidth=.6,
              zorder=3,label="HCSN + posterior")
right.scatter(e,y+.17,s=46,color=colors["e"],edgecolors="white",linewidth=.6,
              zorder=3,label="EWMA + posterior")
right.scatter(b,y,marker="D",s=34,color=colors["b"],zorder=4,label="Unknown-process Bayes")
for i in range(6):
    right.plot([min(h[i],e[i],b[i]),max(h[i],e[i],b[i])],[i,i],
               color="#CCD3DB",linewidth=1.1,zorder=1)
right.set_xlim(65,100)
right.set_xticks([65,70,75,80,85,90,95,100])
right.set_xlabel("Accuracy on the same new observations (%)")
right.set_title("B  Strong baseline accuracy",loc="left",fontweight="bold",pad=14)
left.legend(loc="lower left",bbox_to_anchor=(0,1.15),frameon=False,fontsize=9,ncol=1)
right.legend(loc="lower left",bbox_to_anchor=(0,1.10),frameon=False,fontsize=9,ncol=1)
fig.suptitle("Frozen posterior edits: gains and retention failures",
             x=.20,y=.98,ha="left",fontsize=17,fontweight="bold",color="#172B3A")
fig.text(.20,.918,"Six known families · 128 independent mirror pairs per family · Frozen F32 fields",
         fontsize=10,color="#526371")
fig.text(.20,.09,"Both candidates fail the high-hazard gate (pink row); the other five family gates pass.",
         fontsize=10,color=colors["fail"])
fig.text(.20,.052,"Observed task gates and paired point estimates. Population noninferiority remains unestablished.",
         fontsize=9,color="#526371")
fig.savefig(root/"HCSN_R4_New_Data_Retention.png",dpi=190,facecolor="white")
fig.savefig(root/"HCSN_R4_New_Data_Retention.pdf",facecolor="white",
            metadata={"Title":"Frozen HCSN posterior edits: new-data retention","Author":"Hepta HCSN research audit"})
print(json.dumps({"figure":"HCSN_R4_New_Data_Retention","model_calls":0,
                  "counts_source":d["data_commit"],"hcsn_delta_pp":list(h-hb),"ewma_delta_pp":list(e-eb),
                  "hcsn_gate_pass":list(map(bool,h-hb>=gate)),"ewma_gate_pass":list(map(bool,e-eb>=gate))}))
