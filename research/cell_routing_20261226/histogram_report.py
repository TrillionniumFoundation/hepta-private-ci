"""Apply the original language verdicts, then the separate compression criterion."""
import json
from pathlib import Path
from statistics import fmean,median
import sys

from block_report import report
from block_sources import SIZES,TEXT_LANGS
from massive_panel import body,require

HERE=Path(__file__).resolve().parent


def analyze(full,records):
    n=int(full["name"])
    require(n in SIZES and full==report(full["records"],str(n)),"expanded recount")
    require([z["seed"] for z in records]==list(range(6)),"seed order")
    timed=[]
    drift=[]
    groups={}
    for z in records:
        require(z["size"]==n and z["prep_ns"]>0 and z["pairs"]<=784,"shape")
        require(z["counted"]==records[0]["counted"] and z["training"]==records[0]["training"],
                "lessons")
        i=z["seed"]
        for k in ["weighted"]+([] if i<4 else ["expanded"]):
            seq=z[k]
            require(len(seq["states"])==len(seq["ns"])==8 and
                    all(a<b for a,b in zip([0]+seq["ns"][:-1],seq["ns"],strict=True)),"time")
        if i<4:
            r=full["records"][i]
            require(z["training"]==r["lessons"] and "expanded" not in z,"match")
            timed.append((z["weighted"]["ns"][-1]+z["prep_ns"])/r["ns"]["edit8"])
        else:
            require(len(z["comparison"])==8,"paired sweeps")
            drift.extend(z["comparison"])
    for lang in TEXT_LANGS:
        a=[r["values"]["edit8"]["test"][lang] for r in full["records"]]
        b=[z["weighted"]["scores"]["test"][lang] for z in records[:4]]
        require(all(x["rows"]==y["rows"] and x["starts"]==y["starts"] for x,y in zip(a,b,strict=True)),
                "same evaluation")
        diff=max(abs(x["loss"]-y["loss"]) for x,y in zip(a,b,strict=True))
        eq=all(x[k]==y[k] for x,y in zip(a,b,strict=True) for k in ("hits","exact","symbols"))
        groups[lang]=dict(identical_counts=eq,max_loss_delta=diff,
                          mean_loss_delta=abs(fmean(x["loss"] for x in a)-fmean(x["loss"] for x in b)))
    ratio=median(timed)
    ok=ratio<1. and all(z["identical_counts"] and z["mean_loss_delta"]<=1.e-8 for z in groups.values())
    return dict(language=groups,paired_cost=timed,ratio=ratio,passes=ok,
                matched=[(r["prep_ns"]+r["weighted"]["ns"][-1])/r["expanded"]["ns"][-1]
                         for r in records[4:]],
                first_changes=sum(x["top"] for x in drift),
                five_changes=sum(x["path"] for x in drift),
                pairs_checked=len(drift)*784,max_abs_weight=max(z["weight"] for z in drift))


def run():
    records=json.loads((HERE/"histogram_run.json").read_bytes())
    require(len(records)==18,"all sizes")
    stats={}
    for n in SIZES:
        full=json.loads((HERE/f"block_{n}.json").read_bytes())
        stats[n]=analyze(full,[r for r in records if r["size"]==n])
    return stats


if __name__=="__main__":
    sys.stdout.buffer.write(body(run())+b"\n")
