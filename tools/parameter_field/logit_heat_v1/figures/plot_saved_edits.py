"""Plot already-saved measurements. No fitting or head execution."""
from pathlib import Path
import argparse, hashlib, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

def main():
    p=argparse.ArgumentParser()
    for n in ("direct-json","observations","baseline-json","output-dir"): p.add_argument("--"+n,required=True)
    a=p.parse_args(); out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=False)
    direct=json.loads(Path(a.direct_json).read_text()); baseline=json.loads(Path(a.baseline_json).read_text())
    with np.load(a.observations,allow_pickle=False) as z:
        old=z["old_test_logits"]; new=z["candidate_test_logits"]; y=z["test_labels"]
    def nll(v):
        m=np.max(v,axis=1)
        return m+np.log(np.sum(np.exp(v-m[:,None]),axis=1))-v[np.arange(len(y)),y]
    before=nll(old); after=nll(new)
    oc=old.argmax(1)==y; nc=new.argmax(1)==y
    groups=[(oc==nc,"Other test rows","#8292a0",.35),(~oc&nc,"30 wrong to correct","#007e87",.9),(oc&~nc,"4 correct to wrong","#db692f",1)]
    values=[direct["continuous_parent"]["test"],direct["results"]["float64"]["test"],baseline["models"]["pixels_softmax"]["test"]]
    counts=[v["correct"] for v in values]; capacities=[80,1880,650]
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig,ax=plt.subplots(1,2,figsize=(11.5,4.7),gridspec_kw={"width_ratios":[1,1.25]})
    ax[0].bar(range(3),[100*v["accuracy"] for v in values],color=["#61798a","#007e87","#b9b7ae"],width=.62)
    for i,v in enumerate(values): ax[0].text(i,100*v["accuracy"]+1.6,f'{v["correct"]}/450\nNLL {v["mean_nll"]:.3f}',ha="center",fontsize=9)
    ax[0].set(xticks=range(3),xticklabels=["8-gate parent\n80 coefficients","Parent + heat cell\n1,880 coefficients","Pixel softmax\n650 parameters"],ylabel="Test accuracy (%)",ylim=(0,108),title="Saved models on the same 450 rows")
    for mask,label,color,alpha in groups: ax[1].scatter(before[mask],after[mask],s=18,color=color,alpha=alpha,label=label,edgecolors="none")
    limit=max(before.max(),after.max())*1.04
    ax[1].plot([0,limit],[0,limit],color="#444444",linestyle="--",linewidth=.8)
    ax[1].set(xlabel="Parent per-row NLL",ylabel="Edited per-row NLL",xlim=(0,limit),ylim=(0,limit),title="Every test row retained")
    ax[1].legend(frameon=False,loc="upper left",fontsize=8)
    fig.suptitle("Direct heat-cell edit: gains, regressions and capacity",fontsize=14,y=.99)
    fig.text(.04,.015,"Fixed reused panel; +180 kernel centers. Model capacities and arithmetic differ. No new fit or selection for this figure.",fontsize=9)
    fig.tight_layout(rect=(0,.06,1,.95))
    for ext in ("png","svg","pdf"): fig.savefig(out/("digits_saved_edit_comparison."+ext),dpi=200)
    data={"source_sha256":{k:hashlib.sha256(Path(f).read_bytes()).hexdigest() for k,f in (("direct_result",a.direct_json),("observations",a.observations),("strong_baseline_result",a.baseline_json))},
          "counts":counts,"parameter_scalars":capacities,"nll":[v["mean_nll"] for v in values],"paired_wrong_to_correct":int((~oc&nc).sum()),"paired_correct_to_wrong":int((oc&~nc).sum()),"all_paired_rows":len(y),"new_science_executions":0}
    (out/"DATA.json").write_text(json.dumps(data,indent=2)+"\n"); print(json.dumps(data))
if __name__=="__main__": main()
