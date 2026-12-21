"""Render frozen aggregates without model inference or test examples."""
import argparse,hashlib,json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
EXPECTED="91b3657c1cd674b2dbd23607182a24ccdc82ec393c753361bed907d7e81d4447"
ARMS=("zero_edit","ridge_full","adam_full","ridge_no_bias","adam_no_bias","ridge_bias_only","adam_bias_only")
LABELS=("Original checkpoint","Ridge: full readout","Adam: full readout","Ridge: weights only","Adam: weights only","Ridge: bias only","Adam: bias only")
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--preview",type=Path)
    args=ap.parse_args()
    raw=args.input.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=EXPECTED: raise ValueError("Expected frozen aggregate result")
    data=json.loads(raw)
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"svg.fonttype":"none","svg.hashsalt":"hepta-wsp-frozen-result-20261220"})
    fig,axes=plt.subplots(1,2,figsize=(12,6.1),sharey=True)
    colors=["#254755" if a=="zero_edit" else "#3F82B5" if a.startswith("ridge") else "#D98D39" for a in ARMS]
    for ax,key,title in zip(axes,("trained_raw","trained_anchored_folded"),("Raw body","Anchored body")):
        scores=data["models"][key]["scores"]
        for arm in ARMS:
            s=scores[arm]
            assert s["rows"]==3498 and abs(s["accuracy"]-s["correct"]/s["rows"])<1e-14
        values=[100*scores[a]["accuracy"] for a in ARMS]
        ax.barh(range(7),values,color=colors,height=.63,zorder=2)
        ax.axvline(values[0],color="#254755",linestyle=(0,(4,3)),linewidth=1.2,zorder=3)
        for y,v in enumerate(values): ax.text(v+1.15,y,f"{v:.2f}%",va="center",ha="left",fontsize=9,color="#26333B",bbox={"facecolor":"white","edgecolor":"none","pad":.5},zorder=5)
        ax.set_title(title,loc="left",fontsize=13,weight="bold",pad=13)
        ax.set_xlim(0,103); ax.set_xticks([0,20,40,60,80,100])
        ax.set_xlabel("Official-split accuracy (%)")
        ax.set_yticks(range(7),LABELS); ax.tick_params(axis="y",length=0)
        ax.grid(axis="x",color="#DDE3E8",linewidth=.8,zorder=0)
        for spine in ax.spines.values(): spine.set_visible(False)
    axes[0].invert_yaxis()
    fig.suptitle("Direct readout fitting did not improve either checkpoint",x=.02,y=.98,ha="left",fontsize=16,weight="bold",color="#18333F")
    fig.text(.02,.045,"14 frozen candidates; one official-split evaluation (n = 3,498). Historical exposure cannot be excluded.\nAll 12 nonzero edits failed the quality gate. Fixed-body comparison; Adam uses 512 steps. Point estimates only.",fontsize=9,color="#4E5E68",va="bottom")
    fig.subplots_adjust(left=.19,right=.98,top=.85,bottom=.17,wspace=.10)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(args.output,format="svg",metadata={"Date":None,"Creator":"Hepta WSP aggregate renderer","Description":"Frozen HCSN results; no inference or test examples read."})
    if args.preview: fig.savefig(args.preview,format="png",dpi=130)
    plt.close(fig)
    print(json.dumps({"input_sha256":EXPECTED,"matplotlib":matplotlib.__version__,"model_forwards":0,"new_test_evaluations":0,"output_bytes":args.output.stat().st_size,"output_sha256":hashlib.sha256(args.output.read_bytes()).hexdigest()}))
if __name__=="__main__": main()
