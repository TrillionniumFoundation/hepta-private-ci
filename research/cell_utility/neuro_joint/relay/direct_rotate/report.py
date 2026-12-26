"""Paired comparisons. Average four random scores within one panel and starting owner."""
from collections import Counter
import json
from statistics import mean,median
import sys

from ..direct_history.report import contrast
from .lock import HERE
from .replay import FIELDS
from .schedule import EXTRA,RANDOM,REGIMES,RULES


def ledger(row):
    return [dict(zip(FIELDS,v,strict=True)) for v in row["ledger"]]


def costs(roots):
    groups = [ledger(r) for r in roots]
    steps = [v for g in groups for v in g]
    selected = [v for v in steps if v["take"]]
    result = {k:sum(v[k] for v in steps) for k in
              ("credit","common","paid","charge","draw","deficit","pending","suffix","short")}
    result.update(balance=sum(g[-1]["balance"] for g in groups),virtual=sum(g[-1]["virtual"] for g in groups),
                  full=sum(all(v["take"] for v in g) for g in groups),
                  deferred=sum(not (v["take"] or v["suffix"]) for v in steps),
                  rejected=sum(v["paid"] for v in steps if not v["take"]),
                  last_pending=sum(g[-1]["pending"] for g in groups),
                  confirmed=len(selected),used=sum(v["take"] for g in groups for v in g[:-1]),
                  terminal=sum(g[-1]["take"] for g in groups),
                  terminal_bytes=sum(g[-1]["paid"] for g in groups if g[-1]["take"]),
                  switches=sum(v["root"]!=v["next"] for v in selected))
    for k in ("roots","active","edges","peak","endpoint"):
        result[k] = mean(r[k] for r in roots)
        result[k+"_max"] = max(r[k] for r in roots)
    return result


def series(panels,regime,mode,subset="later",kind="shared",field="brier"):
    exercise = ("natural","incremental") if mode=="incremental" else (regime,mode)
    cat,name = exercise
    choices = RANDOM if mode=="random" else (name,)
    return [mean(p[cat][arm][i][subset][kind][field] for arm in choices)
            for p in panels for i in range(8)]


def scores(panels,regime,mode,subset="later",kind="shared"):
    brier = series(panels,regime,mode,subset,kind)
    hit = series(panels,regime,mode,subset,kind,"hit")
    compared = {k:contrast(brier,series(panels,regime,k,subset,kind))
                for k in ("incremental","fixed","cycle","random")}
    return dict(brier=mean(brier),hit=mean(hit),
                worst_start=max(mean(brier[i::8]) for i in range(8)),compared=compared)


def headroom(roots):
    pairs = [v for r in roots for v in r.get("margins",())]
    if not pairs:
        return {}
    result = {}
    for k,values in zip(("past","next"),zip(*pairs,strict=True),strict=True):
        result[k] = dict(positive=sum(t>0 for t in values),zero=sum(t==0 for t in values),
                         negative=sum(t<0 for t in values),mean=mean(values),min=min(values),max=max(values))
    return result


def timing(clock,regime,name):
    rows = [dict(v) for p in clock["panels"].values() for v in p["paths"][regime][name]]
    for r in rows:
        r["path"] = sum(v for k,v in r.items() if k not in ("audit","own_credit"))
    return {k:round(median(r.get(k,0) for r in rows)/1.e6,5) for k in sorted(set().union(*rows))}


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_text())["panels"]
    baseline = json.loads((HERE/"../direct_hybrid/results.json").read_text())["panels"]
    old = [case["methods"]["mixed"] for group in baseline.values() for case in group]
    print("previous",sum(v["charged"] for g in old for v in g["ledger"]))
    for regime in REGIMES:
        print(regime)
        for name in next(iter(data.values()))[regime]:
            if name!="incremental":
                cases = [row for p in data.values() for row in p[regime][name]]
                c = costs(cases)
                print(name,c,"notice",EXTRA*c["confirmed"]*int(name!="plain"),headroom(cases))
            for subset in ("all","later"):
                for kind in ("shared","edited"):
                    print(name,subset,kind,scores(data.values(),regime,name,subset,kind))
        for d in ("airline","retail"):
            for order in ("forward","reverse"):
                group = [p for k,p in data.items() if k.startswith(d) and k.endswith(order)]
                for m in ("price","near","cycle","fixed","random"):
                    print(d,order,m,scores(group,regime,m))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        clock = json.loads((HERE/path).read_text())
        print(path,clock["total"]/1.e9)
        for reg in REGIMES:
            for name in RULES:
                print(reg,name,timing(clock,reg,name))
