#!/usr/bin/env python3
"""Render previously audited scores; no model calls or candidate selection."""
import argparse,csv,hashlib,json,pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
p=argparse.ArgumentParser();p.add_argument("--paired",required=True);p.add_argument("--scan",required=True);p.add_argument("--out",required=True);a=p.parse_args()
paired=pathlib.Path(a.paired);scanp=pathlib.Path(a.scan);out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True)
data=json.loads(paired.read_text());scan=json.loads(scanp.read_text())
assert data["seed_count"]==3 and len(data["cases"])==9 and data["test_selected_winner"] is None
methods=["analytic_all","analytic_localized","adam_all","adam_localized","bias_outlier_raw"]
labels=["Analytic\nall","Analytic\nrow","Adam\nall","Adam\nrow","Bias\nrule"]
seeds=[1001,2002,3003];colors=["#19737c","#c26325","#6c57a2"]
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,"axes.titleweight":"bold","svg.hashsalt":"hepta-wsp-bd719729-v17"})
fig,axes=plt.subplots(2,2,figsize=(13.5,9));rows=[]
for ax,variant,panel in zip([axes[0,0],axes[0,1],axes[1,0]],["BASE","BIAS","US1"],["A","B","C"]):
 cases=[c for c in data["cases"] if c["variant"]==variant];assert len(cases)==3
 source=sum(c["source_test_correct"] for c in cases)/300;allvals=[]
 for j,method in enumerate(methods):
  values=[]
  for case in cases:
   value=case["methods"][method]["test_delta_correct"]/100;values.append(value);allvals.append(value);k=seeds.index(case["seed"])
   ax.scatter(j+(k-1)*.12,value,color=colors[k],s=39,zorder=4,edgecolors="white",linewidths=.5)
   rows.append({"panel":variant,"case":case["case"],"method":method,"source_correct":case["source_test_correct"],"candidate_correct":case["methods"][method]["test_correct"],"rows":10000,"delta_percentage_points":value})
  ax.hlines(sum(values)/3,j-.27,j+.27,color="#223047",linewidth=2.4,zorder=5)
 ax.axhline(0,color="#737d8d",linewidth=.9);ax.grid(axis="y",alpha=.18);ax.set_axisbelow(True);ax.set_xticks(range(5),labels);ax.set_xlim(-.6,4.6)
 ax.set_ylabel("Test accuracy change (percentage points)");ax.set_title(f"{panel}   MNIST {variant}  |  source {source:.4f}%",loc="left",pad=13)
 lo,hi=min(allvals+[0]),max(allvals+[0]);m=max((hi-lo)*.18,.025);ax.set_ylim(lo-m,hi+m)
ax=axes[1,1];names=["Gold\noriginal","Gold\nreversed","Teacher\noriginal","Teacher\nreversed","Direct\nsaved"]
counts=[scan["new300"][k] for k in ["E0_O0","E0_O1","E1_O0","E1_O1"]]+[scan["direct_reference_correct"]];values=[100*x/scan["new_rows"] for x in counts]
ax.bar(range(5),values,color=["#aab2be","#aab2be","#5a91a4","#1f657c","#765b98"],width=.65)
for i,(v,c) in enumerate(zip(values,counts)):ax.text(i,v+2.3,f"{c}/2568\n{v:.2f}%",ha="center",va="bottom",fontsize=9)
ax.set_ylim(0,115);ax.set_xticks(range(5),names);ax.set_ylabel("SCAN exact match (%)");ax.set_title("D   SCAN  |  fixed step 300",loc="left",pad=13);ax.grid(axis="y",alpha=.18);ax.set_axisbelow(True)
ax.text(.5,.43,"Teacher order contrast\n+42/2568 = +1.6355 pp",ha="center",va="center",transform=ax.transAxes,fontsize=9,color="#34485e")
fig.suptitle("Direct weight editing and training: frozen comparisons",x=.07,ha="left",fontsize=17,fontweight="bold",y=.99)
fig.text(.07,.952,"MNIST: three paired training seeds; candidates selected using validation before test-label decoding.",fontsize=10,color="#47566c")
fig.legend([Line2D([],[],marker="o",linestyle="",color=c) for c in colors]+[Line2D([],[],color="#223047",linewidth=2.4)],["Seed 1001","Seed 2002","Seed 3003","Mean"],loc="lower left",bbox_to_anchor=(.065,.05),ncol=4,frameon=False)
fig.text(.07,.033,"All negative cases retained. Candidate menus and compute differ. SCAN test inputs were pre-exposed;",fontsize=9,color="#47566c")
fig.text(.07,.015,"E changes support, labels and weighting jointly. All four step-300 arms retain 996/1000 old-task matches. Descriptive scope.",fontsize=9,color="#47566c")
fig.subplots_adjust(left=.075,right=.98,top=.90,bottom=.15,wspace=.23,hspace=.36)
for ext in ["svg","png"]:
 path=out/f"WSP_FIXED_COMPARISONS_20270101.{ext}";assert not path.exists();fig.savefig(path,dpi=170,metadata={"Date":None} if ext=="svg" else {})
plt.close(fig)
with (out/"WSP_FIXED_COMPARISON_PLOTTED_ROWS.csv").open("x",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
ident=lambda q:{"path":str(q),"bytes":q.stat().st_size,"sha256":hashlib.sha256(q.read_bytes()).hexdigest()}
receipt={"schema":"hepta.wsp.saved-score-figure.v1","inputs":[ident(paired),ident(scanp)],"outputs":[ident(q) for q in sorted(out.iterdir())],"MNIST_plotted_rows":len(rows),"model_forwards":0,"training_steps":0,"new_candidate_selection":False,"plot_only":True,"no_significance_tests":True}
(out/"FIGURE_PROVENANCE.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt))
