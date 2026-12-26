"""Render the fixed V3 counts and PPL after its saved-evidence audit passes."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--result", type=Path, required=True)
ap.add_argument("--audit", type=Path, required=True)
ap.add_argument("--output", type=Path, required=True)
args = ap.parse_args()
result = json.loads(args.result.read_bytes())
audit = json.loads(args.audit.read_bytes())
assert result["overall_passed"] is True and audit["passed"] is True
assert audit["inputs"]["RESULT.json"]["sha256"] == hashlib.sha256(args.result.read_bytes()).hexdigest()
arms = [f"subset_{i:03b}" for i in range(8)] + ["adam32_lr001"]
formats = ["train", "qa", "arrow", "word_answer"]
audited = {(r["condition"], r["template"]): r["primary_correct"] for r in audit["generation_review"]["metrics"]}
counts = np.array([[result["metrics"]["paired_formats"][f][a]["correct"] for f in formats] for a in arms], dtype=int)
assert all(int(counts[i,j]) == audited[a,f] for i,a in enumerate(arms) for j,f in enumerate(formats))
ppl_arms = ["subset_000", "subset_111", "adam32_lr001"]
ppl = [result["metrics"][a+"/wikitext"]["perplexity"] for a in ppl_arms]
assert all(ppl[i] == audit["cost_and_forward_review"]["ppl"][a]["perplexity"] for i,a in enumerate(ppl_arms))
args.output.mkdir(parents=True, exist_ok=True)
stem = args.output/"ICL_V3_Nine_Arm_Quality_Comparison"
for suffix in (".png", ".svg", "_DATA.json"):
    assert not Path(str(stem)+suffix).exists()
plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":10, "axes.titleweight":"bold",
                     "svg.fonttype":"none", "svg.hashsalt":"icl-v3-fixed-nine-arm-comparison"})
fig = plt.figure(figsize=(12.6,6.9), facecolor="white")
grid = fig.add_gridspec(1,2, width_ratios=(1.75,1), left=.18, right=.97, top=.82, bottom=.21, wspace=.55)
ax = fig.add_subplot(grid[0,0])
heat = ax.imshow(counts, cmap="cividis", vmin=0, vmax=114, aspect="auto", interpolation="nearest")
labels = ["000  No edit", "001  Down", "010  Up", "011  Up + down", "100  Gate",
          "101  Gate + down", "110  Gate + up", "111  Full patch", "Adam 32, lr = 0.01"]
ax.set_yticks(range(9), labels, fontsize=10)
ax.set_xticks(range(4), ["Main", "Q&A", "Arrow", "Word answer"], fontsize=10)
ax.tick_params(length=0, pad=8)
ax.set_title("(a) Correct answers / 114", loc="left", pad=16)
for i in range(9):
    for j in range(4):
        ax.text(j,i,str(int(counts[i,j])),ha="center",va="center",fontsize=12,
                fontweight="bold" if i in (7,8) else "normal", color="white" if counts[i,j]<60 else "#132229")
for y in (.5,7.5): ax.axhline(y,color="white",lw=1.6)
for spine in ax.spines.values(): spine.set_visible(False)
bar = fig.colorbar(heat, ax=ax, fraction=.045, pad=.035, ticks=(0,30,60,90,114))
bar.ax.tick_params(labelsize=9)
bar.set_label("Frozen author primary score",fontsize=9,labelpad=8)
ax2 = fig.add_subplot(grid[0,1])
ax2.bar(range(3),ppl,width=.65,color=("#607e95","#24877f","#c4884b"),zorder=3)
ax2.set_xticks(range(3),["No edit","Full patch","Adam 32"],fontsize=10)
ax2.set_ylim(0,22)
ax2.set_ylabel("Perplexity (lower is better)")
ax2.set_title("(b) Same 24 WikiText windows",loc="left",pad=16)
ax2.grid(axis="y",color="#dce2e6",lw=.6,zorder=0)
for name in ("top","right"): ax2.spines[name].set_visible(False)
for i,value in enumerate(ppl):
    sub = "reference" if i==0 else f"{(value/ppl[0]-1)*100:+.2f}%"
    ax2.text(i,value+.35,f"{value:.4f}\n{sub}",ha="center",va="bottom",fontsize=10)
fig.suptitle("Published weight patch vs. fixed same-support training",x=.18,y=.945,ha="left",fontsize=17,fontweight="bold")
fig.text(.18,.885,"Qwen2.5-0.5B · FP32 · bits = gate / up / down · one completed frozen run",fontsize=10.5,color="#40515c")
fig.text(.18,.105,"Previously exposed 114-example cohort; the original prefix-accepting author scorer is preserved. No error bars: one fixed run.",fontsize=9,color="#40515c")
fig.text(.18,.07,"Full patch and Adam share 2,688 editable coordinates; norms and historical discovery cost are not matched. Adam: train16, 32 steps, lr 0.01.",fontsize=9,color="#40515c")
fig.savefig(str(stem)+".png",dpi=300,facecolor="white",metadata={"Description":"V3 fixed nine-arm comparison; original saved evidence independently audited."})
fig.savefig(str(stem)+".svg",facecolor="white",metadata={"Date":None,"Description":"V3 fixed nine-arm comparison; original saved evidence independently audited."})
plt.close(fig)
data = {"schema":"icl-v3-quality-figure-data-v1", "arms":arms, "formats":formats, "correct_out_of_114":counts.tolist(),
        "ppl_arms":ppl_arms,"ppl":ppl,"new_model_calls":0,"new_tokenizer_calls":0,
        "result_sha256":hashlib.sha256(args.result.read_bytes()).hexdigest(),"audit_sha256":hashlib.sha256(args.audit.read_bytes()).hexdigest(),
        "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"matplotlib":matplotlib.__version__,"numpy":np.__version__,
        "files":[{"name":Path(str(stem)+s).name,"bytes":Path(str(stem)+s).stat().st_size,
                  "sha256":hashlib.sha256(Path(str(stem)+s).read_bytes()).hexdigest()} for s in (".png",".svg")]}
Path(str(stem)+"_DATA.json").write_text(json.dumps(data,indent=2)+"\n")
print(json.dumps(data,ensure_ascii=False))
