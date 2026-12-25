"""Every frozen readout arm; no new scoring or model selection."""
import argparse,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def plot(source,dest):
 r=json.loads(source.read_text())["summaries"]
 groups=[f"{f}_{s}" for f in ("constant","raw","centered") for s in ("direct","residual")]
 arms=[g+"_"+o for g in groups for o in ("mse","ndu")]
 ce=lambda a:float(r[a]["eval"]["joint_ce"]["lower"]["decimal"])
 q=lambda a:np.array([float(v["decimal"]) for v in r[a]["eval"]["mean_quality"]])
 ratio=np.array([(1-q(a))/(1-q("input_copy")) for a in arms])
 fig,ax=plt.subplots(1,2,figsize=(15,7),gridspec_kw={"width_ratios":[1.25,1]})
 for d,o,c in [(-.19,"mse","#3B71A5"),(.19,"ndu","#E18B3A")]:
  v=[ce(g+"_"+o) for g in groups];b=ax[0].bar(np.arange(6)+d,v,.36,label=o.upper(),color=c)
  ax[0].bar_label(b,labels=[f"{x:.3f}" for x in v],fontsize=8,padding=3)
 ax[0].axhline(ce("input_copy"),color="#22845B",ls="--",label="Input copy")
 ax[0].axhline(ce("constant_p_gray127_silence"),color="gray",ls=":",label="p / gray / silence")
 ax[0].set_xticks(range(6),[g.replace("_","\n").title() for g in groups]);ax[0].set_ylim(0,1)
 ax[0].set_ylabel("Decoded joint certainty equivalent");ax[0].legend(loc="lower right")
 ax[0].set_title("A. All twelve predeclared readouts",loc="left")
 im=ax[1].imshow(np.log2(ratio),cmap="RdBu_r",vmin=-2,vmax=2,aspect="auto")
 ax[1].set_xticks(range(4),["Text","Image","Audio","Video"])
 ax[1].set_yticks(range(12),[a.replace("_"," ") for a in arms],fontsize=9)
 for i in range(12):
  for j in range(4):ax[1].text(j,i,f"{ratio[i,j]:.3f}",ha="center",va="center",fontsize=8)
 ax[1].set_title("B. Error / input-copy error",loc="left")
 fig.colorbar(im,ax=ax[1],fraction=.045,label="log2 error ratio (negative is better)")
 fig.suptitle("Fixed encoder readouts: convergence and decoded performance differ",fontsize=16)
 fig.text(.02,.02,"Eight fixed evaluation packets, repeatedly studied cohort. Every arm has 0/8 exact captions.\nNumerical CE intervals are not population confidence intervals; the same one-emission fee is omitted.",fontsize=10)
 fig.tight_layout(rect=[0,.08,1,.94]);dest.mkdir(parents=True,exist_ok=True)
 for ext in ("png","svg","pdf"):fig.savefig(dest/f"Hepta_NDU_Convex_Readout_20261219.{ext}",dpi=180,bbox_inches="tight")
 plt.close(fig)
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args();plot(a.source,a.output)
