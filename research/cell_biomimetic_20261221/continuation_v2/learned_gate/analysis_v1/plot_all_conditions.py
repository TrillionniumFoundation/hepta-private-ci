"""Render all frozen gate conditions; no fitting, generation, or scoring."""
import argparse,csv,hashlib,json,platform,time
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
PINS={"PAIRED_DIAGNOSTICS.csv":"3884d0ec8b366dfb72840b298419935de4546b720eb705e7fd9ae0e2187c2696","ALL_CONDITIONS.csv":"f634144c2bef986008d1bd223c232633183bf2df81ec91435a44a14747014d3c"}
FAMILIES=["hold_suffix_iid","hold_suffix_shared","mixed_iid","mixed_shared","noise_shift_iid","noise_shift_shared"]
TITLES=["Hold suffix · IID","Hold suffix · shared nuisance","Mixed events · IID","Mixed events · shared nuisance","Noise shift · IID","Noise shift · shared nuisance"]
CONTRASTS=[("learned_q24","fixed_centroid","#2468b4","Learned Q24 − fixed centroid"),("learned_margin_hold_q24","learned_q24","#c85721","Margin HOLD − learned Q24")]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
 a.output.mkdir(exist_ok=False);t0=time.perf_counter();c0=time.process_time();data={}
 for name,pin in PINS.items():
  raw=(a.input/name).read_bytes()
  if sha(raw)!=pin:raise ValueError("changed input: "+name)
  data[name]=list(csv.DictReader(raw.decode().splitlines()))
 assert len(data["PAIRED_DIAGNOSTICS.csv"])==648 and len(data["ALL_CONDITIONS.csv"])==126
 plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.titlesize":12,"axes.labelsize":10,"svg.fonttype":"none","pdf.fonttype":42})
 fig,axs=plt.subplots(3,2,figsize=(11.8,10.7),sharex=True)
 x=np.array([32,128,512]);plotted=[]
 for ax,family,title in zip(axs.flat,FAMILIES,TITLES):
  ax.axhline(0,color="#4d5560",linewidth=.85,zorder=1)
  for candidate,baseline,color,label in CONTRASTS:
   rs=sorted([r for r in data["PAIRED_DIAGNOSTICS.csv"] if r["family"]==family and r["candidate"]==candidate and r["baseline"]==baseline and r["metric"]=="two_slot_mean_nmse"],key=lambda r:int(r["horizon_events"]))
   assert [int(r["horizon_events"]) for r in rs]==x.tolist()
   ys=np.array([[float(r["paired_seed_"+str(i)+"_difference"]) for r in rs] for i in range(8)])
   means=ys.mean(axis=0);assert np.allclose(means,[float(r["mean"]) for r in rs],rtol=0,atol=1e-14)
   for yi in ys:ax.plot(x,yi,color=color,alpha=.2,linewidth=.9,zorder=2)
   ax.plot(x,means,color=color,linewidth=2.5,marker="o",markersize=4.5,zorder=3)
   plotted.append({"family":family,"candidate":candidate,"baseline":baseline,"horizons":x.tolist(),"seed_differences":ys.tolist(),"means":means.tolist()})
  ax.set_title(title,loc="left",fontweight="bold");ax.set_xscale("log",base=2);ax.set_xticks(x);ax.set_xticklabels(["32","128","512"])
  ax.set_ylabel("Two-slot NMSE difference");ax.grid(axis="y",color="#d8dce2",linewidth=.6,alpha=.8);ax.set_axisbelow(True)
  ax.spines[["top","right"]].set_visible(False);ax.tick_params(axis="x",which="minor",bottom=False)
 for ax in axs[-1]:ax.set_xlabel("Events per episode (nested horizons)")
 fig.suptitle("A single HOLD threshold has different effects across tasks",x=.07,y=.99,ha="left",fontsize=17,fontweight="bold")
 fig.text(.07,.955,"All six frozen conditions · 8 paired seed groups · 64 episodes per group",fontsize=11,color="#454e5a")
 handles=[Line2D([0],[0],color=c,linewidth=2.5,marker="o",markersize=4,label=l) for _,_,c,l in CONTRASTS]
 fig.legend(handles=handles,loc="upper left",bbox_to_anchor=(.06,.945),ncol=2,frameon=False,fontsize=10.5)
 fig.text(.07,.035,"Negative favors the first policy named in each contrast. Thin lines: individual paired seeds; thick lines: arithmetic means.",fontsize=9,color="#454e5a")
 fig.text(.07,.017,"Each panel has its own vertical scale. Saved-data description; horizons share observations and are not independent trials.",fontsize=9,color="#454e5a")
 fig.subplots_adjust(left=.09,right=.98,bottom=.09,top=.86,hspace=.35,wspace=.24)
 outputs=[]
 for ext in ["png","svg","pdf"]:
  dest=a.output/("gate_all_conditions_paired."+ext);kwargs={"dpi":160} if ext=="png" else {}
  fig.savefig(dest,facecolor="white",**kwargs);b=dest.read_bytes();outputs.append({"path":dest.name,"bytes":len(b),"sha256":sha(b)})
 plt.close(fig);(a.output/"PLOTTED_VALUES.json").write_text(json.dumps(plotted,sort_keys=True,indent=2)+"\n")
 b=(a.output/"PLOTTED_VALUES.json").read_bytes();outputs.append({"path":"PLOTTED_VALUES.json","bytes":len(b),"sha256":sha(b)})
 r={"status":"PASS_SAVED_DATA_PLOT","input_pins":PINS,"panels":6,"contrasts_per_panel":2,"seed_lines_per_contrast":8,"nested_horizons":[32,128,512],"source_sha256":sha(Path(__file__).read_bytes()),"python":platform.python_version(),"numpy":np.__version__,"matplotlib":matplotlib.__version__,"outputs":outputs,"new_fit_calls":0,"new_policy_scores":0,"native_calls":0,"elapsed_wall_seconds":time.perf_counter()-t0,"cpu_seconds":time.process_time()-c0}
 (a.output/"RENDER_RESULT.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n");print(json.dumps(r))
if __name__=="__main__":main()
