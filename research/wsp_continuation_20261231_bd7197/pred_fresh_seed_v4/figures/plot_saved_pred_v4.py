#!/usr/bin/env python3
"""Plot only frozen saved pair differences. No model, RNG or scoring calls."""
from pathlib import Path
import csv,hashlib,json,math,sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/"actual"/"RESULT.json"
EXPECTED="7ab8e7c0ab8470e92e950f740513dc81e4aa7aa3f2d9b27f3fe5cf21cc33396a"
raw=SOURCE.read_bytes()
assert len(raw)==187727 and hashlib.sha256(raw).hexdigest()==EXPECTED
result=json.loads(raw)
assert result["independent_seed_pairs"]==32 and result["dependent_flows"]==64
families=[("markov_iid","Lower hazard (h = 1/8)"),("markov_high_hazard","Higher hazard (h = 1/4)")]
metrics=[("latent_nll","Full-trajectory latent NLL"),("observation_nll","Next-observation NLL"),("terminal_latent_nll","Terminal latent NLL")]
rows=[]
for family,_ in families:
 f=result["families"][family]
 assert f["independent_pairs"]==16
 for metric,_ in metrics:
  c=f["comparisons"]["gaussian_minus_rho_1_128"][metric]
  assert len(c["pair_differences"])==16
  assert abs(math.fsum(c["pair_differences"])/16-c["delta"])<1e-14
  for pair,value in enumerate(c["pair_differences"]):
   rows.append({"family":family,"metric":metric,"pair":pair,"difference_gaussian_minus_rho_1_128":value,"saved_mean":c["delta"],"saved_interval_lower":c["descriptive_bootstrap_interval"][0],"saved_interval_upper":c["descriptive_bootstrap_interval"][1]})
with (HERE/"PRED_FRESH_V4_PLOTTED_ROWS.csv").open("w",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.hashsalt":"hepta-pred-fresh-v4-20270101"})
fig,axes=plt.subplots(2,3,figsize=(14,8.2),sharex="col",sharey=True)
for ri,(family,family_label) in enumerate(families):
 f=result["families"][family]
 for ci,(metric,title) in enumerate(metrics):
  ax=axes[ri,ci]; c=f["comparisons"]["gaussian_minus_rho_1_128"][metric]
  vals=c["pair_differences"];mean=c["delta"];lo,hi=c["descriptive_bootstrap_interval"]
  ax.axvline(0,color="#80909c",linewidth=1,linestyle="--",zorder=0)
  ax.scatter(vals,list(range(1,17)),s=27,c=["#246eaa" if v<0 else "#cf7841" for v in vals],alpha=.82,zorder=3)
  ax.errorbar([mean],[18],xerr=[[mean-lo],[hi-mean]],fmt="D",ms=6,color="#142f4d",elinewidth=2,capsize=4,zorder=4)
  ax.set_ylim(0,21.3);ax.set_yticks([1,4,8,12,16,18]);ax.set_yticklabels(["1","4","8","12","16","Mean"])
  ax.grid(axis="y",alpha=.13);ax.set_axisbelow(True)
  ax.text(.02,.985,f"Mean {mean:+.5f}\nSaved interval [{lo:+.5f}, {hi:+.5f}]",transform=ax.transAxes,va="top",ha="left",fontsize=9)
  if ri==0:ax.set_title(title,fontweight="bold",pad=12)
  if ci==0:ax.set_ylabel(family_label+"\nIndependent mirrored pair")
  if ri==1:ax.set_xlabel("NLL difference (nats): Gaussian minus original reset bank")
fig.suptitle("Fresh-seed posterior comparison: gains and regressions retained",fontsize=17,fontweight="bold",y=.98)
fig.text(.5,.925,"Left of zero: lower loss   |   Right of zero: higher loss   |   16 independent pairs per family",ha="center",fontsize=11,color="#344657")
fig.legend(handles=[Line2D([0],[0],marker="o",color="none",markerfacecolor="#246eaa",label="One mirrored-pair difference"),Line2D([0],[0],marker="D",color="#142f4d",label="Saved mean and descriptive bootstrap interval")],loc="lower center",bbox_to_anchor=(.5,.07),ncol=2,frameon=False)
fig.text(.5,.035,"32 independent pairs, 64 dependent mirrored flows; fixed five-method experiment. Full 14-metric results remain in RESULT.json.",ha="center",fontsize=9,color="#46535e")
fig.text(.5,.015,"This figure does not estimate trading PnL, global NDU utility, or a production adoption effect. No new samples or bootstrap draws were generated.",ha="center",fontsize=9,color="#46535e")
fig.subplots_adjust(left=.075,right=.985,top=.865,bottom=.17,hspace=.24,wspace=.19)
for ext in ("png","svg"):
 fig.savefig(HERE/f"PRED_FRESH_V4_COMPARISON_20270101.{ext}",dpi=190,facecolor="white",metadata={"Description":"Frozen saved-result visualization; no experimental rerun."} if ext=="svg" else {"Description":"Frozen saved-result visualization; no experimental rerun."})
plt.close(fig)
files=[]
for name in ["PRED_FRESH_V4_COMPARISON_20270101.png","PRED_FRESH_V4_COMPARISON_20270101.svg","PRED_FRESH_V4_PLOTTED_ROWS.csv"]:
 b=(HERE/name).read_bytes();files.append({"path":name,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()})
provenance={"schema":"hepta.pred-fresh-v4.figure-provenance.v1","source_result":{"bytes":len(raw),"sha256":EXPECTED},"plotted_rows":len(rows),"new_model_calls":0,"new_scientific_RNG_calls":0,"new_score_calls":0,"bootstrap_intervals":"copied from frozen original RESULT; no new resampling","files":files}
(HERE/"PRED_FRESH_V4_FIGURE_PROVENANCE.json").write_text(json.dumps(provenance,indent=2)+"\n")
print(json.dumps(provenance))
