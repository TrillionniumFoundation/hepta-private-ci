from pathlib import Path
from fractions import Fraction
import csv,hashlib,json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import argparse
parser=argparse.ArgumentParser(description="Render preserved exact fields; no DP or model calls.")
parser.add_argument("--scientific-dir", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args=parser.parse_args()
p=args.scientific_dir
out=args.output
out.mkdir(parents=True, exist_ok=True)
if any(out.iterdir()):
    raise SystemExit("Output directory must be empty")
b=(p/"RESULT.json").read_bytes()
assert hashlib.sha256(b).hexdigest()=="d05700aca9b1757ad842e1ad25c398b20866dd7639f80acdd9290c1b9665d155"
r=json.loads(b);data=[]
for law in ("learned","independent"):
    rows=[]
    for pin in r["laws"][law]["field_rows"]["pages"]:
        raw=(p/pin["name"]).read_bytes()
        assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
        rows.extend(json.loads(x) for x in raw.splitlines())
    assert [x["state"] for x in rows]==list(range(277,-1,-1))
    data.extend({"law":law,"state":x["state"],"edited":x["in_B"],**x["fields"]} for x in reversed(rows))
with (out/"Hepta_278_Exposure_Gain_Exact.csv").open("w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=["law","state","edited","G","p","Hplus","Hold"])
    w.writeheader();w.writerows(data)
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none"})
fig,axs=plt.subplots(2,2,figsize=(11,7))
for c,field in enumerate(("G","p")):
    for row,limit in enumerate((278,25)):
        ax=axs[row,c]
        for law,color,marker in (("learned","#146E8C","o"),("independent","#9C517B","x")):
            part=[d for d in data if d["law"]==law and d["state"]<limit]
            ax.scatter([d["state"] for d in part],[float(Fraction(d[field])) for d in part],
                       s=27 if row else 14,c=color,marker=marker,label=law,alpha=.8)
        ax.axvline(0,color="#B13D38",alpha=.6,lw=1)
        for s in (11,14,17,20):
            if row:ax.axvline(s,color="#DE9B32",alpha=.2,lw=5)
        ax.set_xlim(-2,limit+1);ax.set_ylim(-.008,.105) if field=="G" else ax.set_ylim(-.07,1.12)
        ax.set_title(("All 278 states" if not row else "Detail: original states 0–24")+
                     (" — policy-value gain" if field=="G" else " — first-hit probability"),loc="left",fontsize=11)
        ax.set_xlabel("Original state index (root = 0)")
        ax.set_ylabel("Exact gain, displayed as float" if field=="G" else "First arrival at edited states")
        ax.grid(axis="y",alpha=.18)
axs[0,0].legend(loc="upper right",frameon=False)
fig.suptitle("Local repair succeeds; original start-state gain remains zero",x=.07,ha="left",fontsize=16,fontweight="bold")
fig.text(.07,.923,"Fixed iid00 graph • both original laws • 4 READ→WAIT edits • no new Actor or training",fontsize=10)
fig.text(.07,.055,"Both laws: root gain = 0 and first-hit probability = 0 exactly. Nonzero gain/exposure occurs in only 9 of 278 states.",fontsize=10,color="#823832")
fig.text(.07,.025,"Orange bands: edited states 11, 14, 17, 20. Exact rational fields are retained in the CSV; no DP was recomputed for this figure.",fontsize=8.5)
fig.subplots_adjust(left=.085,right=.98,top=.85,bottom=.16,hspace=.42,wspace=.28)
for ext in ("png","svg"):fig.savefig(out/("Hepta_278_Local_Repair_Zero_Root_Gain."+ext),dpi=180,facecolor="white")
plt.close(fig)
pins=[]
for q in sorted(out.iterdir()):
    if q.is_file() and q.name!="FIGURE_SOURCE_RECEIPT.json":
        raw=q.read_bytes();pins.append({"name":q.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
receipt={"source_result_sha256":hashlib.sha256(b).hexdigest(),"records":556,"source_pages":18,
         "display_fraction_conversions_only":True,"new_DP_Actor_training":0,"root_changed":False,"files":pins}
(out/"FIGURE_SOURCE_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt))
