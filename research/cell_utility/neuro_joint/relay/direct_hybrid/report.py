"""Actual application bytes and fixed reusable reserve shown separately."""
from collections import Counter
import json
from statistics import mean,median
import sys

from ..direct_bids.report import costs
from .lock import HERE
from .protocol import METHODS,HORIZONS


def aggregate(roots,mode):
    rows = [v["methods"][mode] for v in roots]
    groups = [v["ledger"] for v in rows]
    steps = [r for g in groups for r in g]
    fees = sum((Counter(v["fees"]) for v in steps),Counter())
    totals = {k:sum(r[k] for r in steps) for k in
              ("credit","charged","draw","take","suffix","short","forced","pending")}
    totals.update(full=sum(all(r["take"] for r in g) for g in groups),
                  exposed=sum(r["exposure"]>0 for r in steps),
                  deferred=sum(not (r["take"] or r["suffix"]) for r in steps),
                  denial=sum(r["charged"] for r in steps if not r["take"]),
                  spent_short=sum(r["short"] for r in steps if r["take"]),
                  minimum=min(r["balance"] for r in steps),
                  peak=max(r["peak"] for r in steps),exposure=max(r["exposure"] for r in steps),
                  balance=sum(g[-1]["balance"] for g in groups),
                  final_pending=sum(g[-1]["pending"] for g in groups),
                  terminal=sum(g[-1]["take"] for g in groups),
                  consumed=sum(r["take"] for g in groups for r in g[:-1]))
    if totals["full"]==len(rows):
        totals.update(shared=mean(r["later"]["shared"]["brier"] for r in rows),
                      edited=mean(r["later"]["edited"]["brier"] for r in rows))
    return totals,dict(fees)


def horizons(roots,mode):
    active = [v["methods"][mode] for v in roots
              if all(r["take"] and not r["draw"] for r in v["methods"][mode]["ledger"])]
    if not active:
        return []
    records = [r for item in active for r in item["ledger"]]
    fees = sum(r["charged"] for r in records)
    opening = sum(r["fees"]["opening"] for r in records)
    balance = sum(v["ledger"][-1]["balance"] for v in active)
    reserve = 7*METHODS[mode][0]
    return [dict(waves=t,paths=len(active),reserve=reserve,per_wave=reserve/t,
                 opening=opening*(t//4),paid=fees*(t//4),balance=balance*(t//4))
            for t in HORIZONS]


def stage(clock):
    roots = [v for p in clock["panels"].values() for v in p["roots"]]
    print("seconds",clock["total"]/1.e9,clock["binding"]/1.e9,clock["projection"]/1.e9)
    for k in ("shared",*METHODS):
        keys = sorted(set().union(*(v[k] for v in roots)))
        print(k,{j:round(median(v[k].get(j,0) for v in roots)/1.e6,5) for j in keys})


if __name__=="__main__":
    panels = json.loads((HERE/"results.json").read_text())["panels"]
    controls = json.loads((HERE/"../direct_bids/results.json").read_text())["panels"]
    roots = [v for rows in panels.values() for v in rows]
    print("reserve",{k:dict(min=min(group),max=max(group),mean=mean(group)) for k in
                     ("feasible","uniform","personal","low_margin","high_margin")
                     for group in [[r["frontier"][k] for r in roots]]})
    for k in ("client","separate","replaced","replaced_low"):
        print(k,costs(controls.values(),k)[0])
    for k in METHODS:
        print(k,*aggregate(roots,k))
        print("reuse",horizons(roots,k))
        for d in ("airline","retail"):
            for o in ("forward","reverse"):
                group = [r for key,p in panels.items() if key.startswith(d) and key.endswith(o) for r in p]
                s,_ = aggregate(group,k)
                print(d,o,s["take"],s["short"],s["charged"])
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        stage(json.loads((HERE/path).read_text()))
