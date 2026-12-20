"""Plot already verified saved results; no new policy or model evaluation."""
import csv
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parent
paths=[root.parent/"continuous_policy_constant_head_v1/actual_one/CANDIDATES.json",
       root/"actual_one/CANDIDATES.json"]
raw=[p.read_bytes() for p in paths]
assert hashlib.sha256(raw[1]).hexdigest()=="44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0"
records=[json.loads(b)["records"] for b in raw]
q=lambda x:Fraction(int(x[0]),int(x[1]))
chosen=[max(range(len(rs)),key=lambda i:q(rs[i]["tau"])) for rs in records]
assert chosen==[3,3]
c,t=[rs[i] for rs,i in zip(records,chosen)]
rows=[]
for context in range(8):
 for label,r in [("constant",c),("two_stage",t)]:
  vals=[q(x) for x in r["binary64_margin_layer_residuals"][3*context:3*context+3]]
  m=min(vals);rows.append({"context":context,"policy":label,"minimum_normalized_margin":float(m),"numerator":str(m.numerator),"denominator":str(m.denominator)})
snapshot={"inputs":[{"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()} for p,b in zip(paths,raw)],
          "selection_indices":chosen,"scope":"saved exact-real feasibility witness; no F32/NDU/model evaluation",
          "rows":rows,"root_q":t["root_q"],"child_q":t["child_q"]}
(root/"FEASIBILITY_PLOT_DATA.json").write_text(json.dumps(snapshot,indent=2)+"\n")
with (root/"FEASIBILITY_MARGINS.csv").open("w",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.hashsalt":"hepta-two-stage-feasible-v1"})
fig,(a,b)=plt.subplots(1,2,figsize=(12.0,4.8),gridspec_kw={"width_ratios":[1.45,1]})
x=list(range(8));width=.37
a.bar([v-width/2 for v in x],[r["minimum_normalized_margin"] for r in rows if r["policy"]=="constant"],width,color="#C76C48",label="Constant head: best of 3 starts")
a.bar([v+width/2 for v in x],[r["minimum_normalized_margin"] for r in rows if r["policy"]=="two_stage"],width,color="#237E75",label="Two-stage head: selected index 3")
a.axhline(0,color="#28323C",linewidth=1)
a.set_xticks(x,[str(v) for v in x]);a.set_xlabel("Fixed input context")
a.set_ylabel("Minimum normalized margin after fixed guard")
a.set_title("A  Quality feasibility",loc="left",fontweight="bold")
a.grid(axis="y",alpha=.18);a.set_axisbelow(True);a.legend(loc="upper left",fontsize=8.5,frameon=False)
labels=["Text","Image","Audio","Video","STOP"];xx=list(range(5))
b.bar([v-.19 for v in xx],[float(q(v)) for v in t["root_q"]],.38,color="#314C7D",label="Root: 2 steps left")
b.bar([v+.19 for v in xx],[float(q(v)) for v in t["child_q"]],.38,color="#54A49B",label="Child: 1 step left")
b.set_xticks(xx,labels,rotation=20);b.set_ylim(0,.62);b.set_ylabel("Action probability")
b.set_title("B  One shared head, two stages",loc="left",fontweight="bold")
b.grid(axis="y",alpha=.18);b.set_axisbelow(True);b.legend(loc="upper left",fontsize=8.5,frameon=False)
fig.suptitle("A feasible shared output policy on the fixed generation tree",x=.08,ha="left",fontsize=15,fontweight="bold",y=.985)
fig.text(.08,.025,"8 inputs · 72 decision nodes · original 32 quality floors · exact-real witness; F32 execution is a separate check",fontsize=9,color="#46515D")
fig.tight_layout(rect=[.025,.075,.995,.93])
fig.savefig(root/"TWO_STAGE_FEASIBILITY.svg",metadata={"Date":None})
fig.savefig(root/"TWO_STAGE_FEASIBILITY.png",dpi=180,metadata={"Software":"matplotlib"})
plt.close(fig)
print(json.dumps({"figure":"TWO_STAGE_FEASIBILITY.svg","selected_index":3,"source_sha256":snapshot["inputs"][1]["sha256"],"new_model_evaluations":0}))

