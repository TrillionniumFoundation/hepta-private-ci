"""Pinned series and eight non-overlapping two-observation tasks per file."""
from pathlib import Path
import json
import sys

from sense_prepare import HERE,check,digest
from traffic_stream import TREES,sources
from transfer_stream import code,supervise
from year_clock import outcome,quant

PLAN = "6caa1852b3c55552acebad058a42e4f0f9fe7de1791223f8099f65411cf0e099"
MODE = "realKnownCause"
PIN = "539da518f0729a0127e49a764cf2b2d0b6a34977"
WARM = "realTraffic"


def records(mode,repo):
    check(mode in (WARM,MODE) and digest(HERE/"CAUSE_PLAN.md")==PLAN,"frozen")
    check(TREES.setdefault(MODE,(PIN,7))==(PIN,7),"directory")
    yield from sources(mode,repo)


def tasks(x):
    s = max(1,sorted(abs(x[i]-x[i-1]) for i in range(1,168))[83])
    cuts = [168+j*(len(x)-169)//8 for j in range(9)]
    orders = []
    fallback = []
    for l,h in zip(cuts,cuts[1:],strict=False):
        check(h-l>=2,"two observations")
        # The fallback order is the last allowed step, so no look ahead is needed.
        for t in range(l,h-1):
            active = quant(x[t-1]-x[t-2],s)>=16
            if active or t==h-2:
                orders.append(t)
                fallback.append(not active)
                break
    check(len(orders)==8 and all(a+2<=b for a,b in zip(orders,orders[1:])),"settled before next")
    rewards = [outcome(x[i-1],x[i],x[i+1],s)[2] for i in orders]
    return dict(orders=orders,fallback=fallback,gains=rewards)


def labels(row,k):
    g = row["gains"]
    check(k in range(4) and len(g)==8,"schedule")
    return [int(v>0) for v in g[:3+k]+g[-2:]]


def fixed():
    names = ("cause_sources.py","cause_audit.py","cause_value.py","CAUSE_PLAN.md",
             "withheld_supervise.py","withheld_more.py","withheld_complete.py","withheld_trial.rs",
             "withheld_bind.py","agentd_hia.py","prune_study.py")
    return dict(code(),**{k:digest(HERE/k) for k in names})


def run(mode,repo,out,paths):
    out.mkdir(mode=0o700)
    rows = []
    for i,(meta,x) in enumerate(records(mode,repo)):
        trial = supervise(x,out/str(i),paths)
        rows.append(dict(meta=meta,trial=trial))
    check(len(rows)==7,"all series")
    if mode==WARM:
        check(rows==json.loads((HERE/f"transfer_stream_{mode}.json").read_bytes())["rows"],"dev duplicate")
    return dict(mode=mode,plan=PLAN,rows=rows,code=fixed())


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),list(map(Path,sys.argv[4:]))),
                     sort_keys=True,indent=2))
