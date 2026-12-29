"""Reconstruct comparisons from per-block counts. Requires only standard Python."""
from hashlib import sha256
import json
from math import fsum,isfinite
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parent
NAMES=("base","closed","bp1","bp8","adam8")


def check(x):
    if not x:
        raise ValueError("inconsistent HCSN trial")


def review(path,src):
    data=json.loads(path.read_bytes())
    check(data["plan"]=="37b09005374c09746a26ca95ae8b7233e0547172" and
          data["threads"]==1 and data["repeats"]==8 and data["reg"]==.02 and
          data["independent_operators"]==data["consumers"]==0)
    for f,digest in data["scripts"].items():
        check(Path(f).name==f)
        p=src/f
        if not p.exists() and f in {"transfer_input.py","transfer_collect.py","transfer_sources.json"}:
            p=src.parent/"telecom_transfer"/f
        if not p.exists() and f in {"shared_tokens.py","carry_host.py"}:
            p=src.parent/f
        check(sha256(p.read_bytes()).hexdigest()==digest)
    check([r["seed"] for r in data["records"]]==[2963,2965,2967])
    dims=data["data"]["inputs"]
    check(len(dims)==6)
    for i,d in enumerate(dims):
        check(d["total"]>=d["eligible"] and d["before"]==min(48,d["eligible"]) and
              d["before"]-d["removed"]==d["used"]>0 and d["positions"]==64*d["used"])
        if i<4:
            check(d["removed"]==0 and sum(data["data"]["overlap"][i][4:])==0)
    comparisons={}
    for k in ("base","bp1","bp8","adam8"):
        pairs=[]
        ratios=[]
        for r in data["records"]:
            fit=r["fit"]
            check(fit["degrees"]==8448 and fit["observations"]==sum(d["positions"] for d in dims[:4]))
            check(r["restored"] and r["scores"]["base"]["model"]==r["source"] and
                  max(fit["omission_error"])<=1e-9 and len(fit["omission_error"])==4)
            check(fit["observed_decrease"]+1e-9>=fit["predicted_decrease"]>=0)
            check(abs(fit["objectives"]["base"]-fit["objectives"]["closed"]-fit["observed_decrease"])<1e-13)
            for name in NAMES[1:]:
                v=fit["ns"][name]
                check(len(v)==8 and all(type(e) is int and e>0 for e in v) and
                      statistics.median(v)==fit["median_ns"][name])
            if k!="base":
                ratios.append(fit["median_ns"][k]/fit["median_ns"]["closed"])
            for i in range(2):
                x,y = (r["scores"][m]["panels"][i] for m in (k,"closed"))
                count=dims[4+i]["positions"]
                for p in (x,y):
                    check(p["count"]==count and len(p["per_block_loss"])==len(p["per_block_hits"])==count//64)
                    check(all(isfinite(u) and u>=0 for u in p["per_block_loss"]) and
                          abs(fsum(p["per_block_loss"])*64/count-p["nll"])<=1e-10)
                    check(sum(p["per_block_hits"])==p["hits"] and
                          all(type(v) is int and 0<=v<=64 for v in p["per_block_hits"]))
                    a=p["free"]
                    check(a["count"]==16*min(8,count//64) and 0<=a["complete"]*16<=a["matches"]<=a["count"]
                          and 0<=a["changed"]*16<=a["count"])
                pairs.append([x["nll"]-y["nll"],y["hits"]-x["hits"],
                              y["free"]["matches"]-x["free"]["matches"]])
        passed=[v[0]>0 and v[1]>=0 for v in pairs]
        comparisons[k]=dict(gains=pairs,passed=sum(passed),strict_quality=all(passed),
            ratios=ratios,strict_faster=min(ratios)>1 if ratios else None,
            joint=(all(passed) and min(ratios)>1) if ratios else None)
    return dict(file=sha256(path.read_bytes()).hexdigest(),methods=comparisons)


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1]),ROOT),sort_keys=True,allow_nan=False,separators=(",",":")))
