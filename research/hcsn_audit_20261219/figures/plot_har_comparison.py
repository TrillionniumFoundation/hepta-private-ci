"""Plot the frozen HAR comparison from audited original saved metrics."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    data_bytes=args.data.read_bytes()
    data=json.loads(data_bytes)
    methods=["hcsn","gelu","lif","transformer","ridge"]
    names=["HCSN","GELU MLP","LIF","Transformer","Frozen HCSN + ridge"]
    palette=["#1d4ed8","#475569","#0f766e","#9333ea","#b45309"]
    rows={row["model"]:row for row in data["method_means"]}
    f1=np.array([rows[name]["mean_f1"] for name in methods])
    seconds=np.array([rows[name]["mean_wall"] for name in methods])
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,
        "axes.spines.top":False,"axes.spines.right":False,
        "axes.edgecolor":"#cbd5e1","axes.labelcolor":"#334155",
        "xtick.color":"#475569","ytick.color":"#334155",
        "svg.hashsalt":"hcsn-har-original-audit-v1","savefig.facecolor":"white"})
    figure,axes=plt.subplots(1,3,figsize=(15.8,5.15),
        gridspec_kw={"width_ratios":[1.12,1.0,1.35]})
    y=np.arange(5)
    left=axes[0]
    left.scatter(f1,y,s=85,c=palette,zorder=3)
    for index,value in enumerate(f1):
        left.annotate(f"{100*value:.2f}%",(value,index),
                      xytext=(8,0),textcoords="offset points",va="center",fontsize=10)
    left.set_yticks(y,names)
    left.set_ylim(4.5,-.5)
    left.set_xlim(.63,.95)
    left.set_xticks([.65,.75,.85,.95],["65%","75%","85%","95%"])
    left.set_xlabel("Test macro-F1 (three-seed mean)")
    left.set_title("A  Observed task quality",loc="left",fontweight="bold",pad=14)
    left.grid(axis="x",color="#e2e8f0",linewidth=.8)
    middle=axes[1]
    middle.barh(y,seconds,color=palette,height=.53)
    for index,value in enumerate(seconds):
        middle.text(value+.45,index,f"{value:.2f} s",va="center",fontsize=10)
    middle.set_yticks(y,[""]*5)
    middle.set_ylim(4.5,-.5)
    middle.set_xlim(0,30)
    middle.set_xticks([0,10,20,30])
    middle.set_xlabel("Full method time per seed (seconds)")
    middle.set_title("B  Observed total method cost",loc="left",fontweight="bold",pad=14)
    middle.grid(axis="x",color="#e2e8f0",linewidth=.8)
    middle.set_axisbelow(True)
    right=axes[2]
    comps={row["difference"]:row for row in data["comparisons"]}
    for index,method in enumerate(["gelu","lif","transformer"]):
        entry=comps["hcsn-minus-"+method]
        value=100*entry["mean_macro_f1_difference"]
        lo,hi=[100*v for v in entry["descriptive_95_percent_interval"]]
        right.errorbar(value,index,xerr=np.array([[value-lo],[hi-value]]),
                       color="#1d4ed8",fmt="o",ms=7,capsize=5,lw=2,zorder=3)
        right.text(-3.8,index+.32,f"{value:+.2f} pp  [{lo:+.2f}, {hi:+.2f}]",
                   color="#475569",fontsize=9)
    right.axvline(0,color="#64748b",lw=1,linestyle="--")
    right.set_yticks(range(3),["minus GELU","minus LIF","minus Transformer"])
    right.set_ylim(2.7,-.6)
    right.set_xlim(-4.0,6.1)
    right.set_xticks([-4,-2,0,2,4,6])
    right.set_xlabel("HCSN macro-F1 difference (percentage points)")
    right.set_title("C  Paired subject bootstrap",loc="left",fontweight="bold",pad=14)
    right.grid(axis="x",color="#e2e8f0",linewidth=.8)
    figure.suptitle("Original UCI HAR: task quality, full method cost and paired comparisons",
                     x=.035,y=.99,ha="left",fontsize=15,fontweight="bold",color="#0f172a")
    figure.text(.035,.925,
        "3 frozen seeds · official subject test split · 40 epochs per neural model · original Colab T4 execution",
        color="#475569",fontsize=10.5)
    figure.text(.035,.058,
        "Method time includes setup, training, validation, checkpoints, selection and test; shared preparation is separate.",
        color="#475569",fontsize=9)
    figure.text(.035,.026,
        "Intervals: 2,000 paired test-subject resamples, conditional on the three training seeds. All three neural comparisons cross zero.",
        color="#475569",fontsize=9)
    figure.subplots_adjust(left=.135,right=.985,top=.79,bottom=.22,wspace=.52)
    args.output.mkdir(parents=True,exist_ok=True)
    stem=args.output/"HAR_Original_Comparison"
    figure.savefig(stem.with_suffix(".png"),dpi=250)
    figure.savefig(stem.with_suffix(".svg"),metadata={"Date":None})
    figure.savefig(stem.with_suffix(".pdf"),metadata={"CreationDate":None,"ModDate":None})
    plt.close(figure)
    identity={"schema":"hcsn.har.figure-provenance.v1",
        "source_data_sha256":hashlib.sha256(data_bytes).hexdigest(),
        "source_data_git_blob":"90c481c5434ad686a90284285942a498cf1cc7c3",
        "source_audit_commit":"bd7d281163525c7894aa5ea9e597bd534545378c",
        "matplotlib":matplotlib.__version__,"numpy":np.__version__,
        "new_training_or_fitting":False,
        "files":[{"name":path.name,"bytes":path.stat().st_size,
                  "sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
                 for path in sorted(args.output.glob("HAR_Original_Comparison.*"))]}
    with (args.output/"HAR_FIGURE_IDENTITY.json").open("x") as out:
        json.dump(identity,out,indent=2);out.write("\n")
    print(json.dumps(identity))

if __name__=="__main__":
    main()
