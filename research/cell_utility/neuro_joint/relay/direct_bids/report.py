"""Ledger totals and paired task-equal outcomes for all local quote paths."""
from collections import Counter
import json
from statistics import mean,median
import sys

from ..direct_history.report import contrast
from .bids import MODES
from .lock import HERE


def costs(panels,name):
    groups = [r["ledger"] for p in panels for r in p[name]]
    steps = [s for group in groups for s in group]
    deferred = [s for s in steps if not (s["take"] or s["suffix"])]
    finals = [g[-1] for g in groups]
    fees = sum((Counter(s["fees"]) for s in steps),Counter())
    result = {k:sum(s[k] for s in steps) for k in
              ("credit","charged","draw","partial","take","suffix","pending")}
    result.update(deferred=len(deferred),denied_bytes=sum(s["charged"] for s in deferred),
                  min_end_balance=min(s["balance"] for s in steps),
                  terminal=sum(s["take"] for s in finals),
                  terminal_bytes=sum(s["charged"] for s in finals if s["take"]),
                  consumed=sum(s["take"] for g in groups for s in g[:-1]),
                  consumed_bytes=sum(s["charged"] for g in groups for s in g[:-1] if s["take"]),
                  full=sum(all(s["take"] for s in g) for g in groups),
                  caught=sum(a["pending"]>0 and b["take"] for g in groups for a,b in zip(g,g[1:])),
                  final_pending=sum(s["pending"] for s in finals),balance=sum(s["balance"] for s in finals),
                  exposed=sum(s["exposure"]>0 for s in steps),
                  exposure=max(s["exposure"] for s in steps),peak=max(s["peak"] for s in steps))
    return result,dict(fees)


def quality(panels,name,subset="later",kind="shared"):
    values = [r[subset][kind] for p in panels for r in p[name]]
    reference = [r[subset][kind]["brier"] for p in panels for r in p["client"]]
    scores = [r["brier"] for r in values]
    return dict(brier=mean(scores),hit=mean(r["hit"] for r in values),**contrast(scores,reference))


def timings(clock,name):
    values = [dict(r) for v in clock["panels"].values() for r in v["paths"][name]]
    for v in values:
        v["path"] = sum(t for k,t in v.items() if k!="audit")
    return {k:round(median(r.get(k,0) for r in values)/1.e6,5) for k in sorted(set().union(*values))}


if __name__=="__main__":
    panels = json.loads((HERE/"results.json").read_text())["panels"]
    clocks = [json.loads((HERE/p).read_text()) for p in sys.argv[1:] or ("timing.json","timing_repeat.json")]
    for name in ("client",*MODES):
        print(name,*costs(panels.values(),name))
        for subset in ("later","all"):
            for kind in ("shared","edited"):
                print(subset,kind,quality(panels.values(),name,subset,kind))
        for domain in ("airline","retail"):
            for order in ("forward","reverse"):
                group = [p for k,p in panels.items() if k.startswith(domain) and k.endswith(order)]
                print(domain,order,costs(group,name)[0]["take"],quality(group,name),
                      quality(group,name,kind="edited"))
        for clock in clocks:
            print(name,clock["total"]/1.e9,timings(clock,name))
