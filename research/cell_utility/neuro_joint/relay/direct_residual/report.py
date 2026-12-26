from collections import Counter
import json
from statistics import mean,median

from ..direct_plane.report import compare
from .lock import HERE
from .replay import METHODS,STAGES


def read(name):
    return json.loads((HERE/name).read_text())


def outcomes(data,method):
    cases = list(data["panels"].values())
    entries = [e[method] for e in cases]
    records = [v for e in entries for v in e["waves"]]
    extra = [v for v in records if v["new"]]
    used = []
    control = method.split("_")[0]+"_coarse"
    for c in cases:
        path = c[method]["waves"]
        for i,row in enumerate(path[:-1]):
            if row["new"]:
                base = c[control]["waves"][i+1]["observed"]["brier"]
                used.append(path[i+1]["observed"]["brier"]-base)
    ratios = []
    for w in records:
        if w["bounds"] and w["bounds"][0]<w["bounds"][1]:
            ratios.append((w["precise"][1]-w["precise"][0])/(w["bounds"][1]-w["bounds"][0]))
    return dict(ledger=dict(sum((Counter(v["bill"]) for v in records),Counter())),
                total=sum(v["fee"] for v in records),terminal=sum(v["fee"] for v in records if v["unused"]),
                minimum=min(v["nominal"]-v["fee"] for v in records),balance=min(v["balance"] for v in records),
                ratio=[min(ratios),median(ratios),max(ratios)] if ratios else [],
                actual=sum(v["train"]<0 for v in records),extra=len(extra),used=len(used),
                missed=sum(v["candidate"] is not None and v["candidate"]<0 and v["train"]==0 for v in records),
                improved=sum(v<0 for v in used),worse=sum(v>0 for v in used),worst=max(used,default=None),
                change=mean(v["train"] for v in records),
                **{k:{m:mean(e[k][m] for e in entries) for m in ("brier","hit")} for k in ("all","later")})


def profile(clock,method,axis):
    rows = []
    for cases in clock["panels"].values():
        v = {k:sum(x[axis] for x in values) for k,values in zip(STAGES,zip(*cases[method],strict=True),strict=True)}
        v["total"] = sum(v.values())-v["audit"]-v["residual_codec"]
        rows.append(v)
    return {k:round(median(x[k] for x in rows)/1e6,4) for k in rows[0]}


if __name__=="__main__":
    data = read("results.json")
    for k,v in data["panels"].items():
        print(k,*[round(v[m]["later"]["brier"],7) for m in METHODS])
    for m in METHODS:
        print(m,outcomes(data,m))
    for a,b in (("previous_tight","previous_coarse"),("previous_tight","random_tight"),
                ("random_tight","random_coarse")):
        print(a,b,compare(data,a,b))
    for f in ("timing.json","timing_repeat.json"):
        clock = read(f)
        print(f,clock["total"])
        for m in METHODS:
            print(m,profile(clock,m,1),profile(clock,m,0)["total"])
