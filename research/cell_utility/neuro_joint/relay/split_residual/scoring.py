"""Compare the same panels with rank splitting and an optional direct exact response."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import SEEDS
from ..gradient_bounds.codec import allocation,enclosure,receive,send
from ..gradient_bounds.scoring import RATES,scenarios
from ..model import check,sigmoid
from ..reduction.fit import extract
from ..reduction.tree import parts,readout
from ..reduction.range.codecs import bounds,contract
from ..reduction.range.decision.verifier import request_mask
from ..reduction.range.decision.refine.budget.scoring import added,audit_width,replay
from .codec import high,low,merge,packet,ranks
from .lock import HERE,PREVIOUS,bind
from .protocol import run


def audit(values,power,p,ref):
    width = allocation(p)
    totals = [values[0].copy() for _ in range(3)]
    radii = [np.zeros_like(values[0]) for _ in range(3)]
    mismatches = 0
    for i in range(1,8):
        x = values[i]
        y,r = receive(send(x,power[i],width),power[i],len(x),width)
        q = ranks(x,y,r)
        head,tail = packet(q>>5,3),packet(q&31,5)
        u,a,top = high(head,y,r)
        v,b = low(tail,y,r,top)
        mismatches += int(np.count_nonzero(merge(top,tail)!=q))
        for j,(center,h) in enumerate(((y,r),(u,a),(v,b))):
            check(np.all(np.abs(center-x)<=h+1e-12),"coordinate")
            totals[j] += center
            radii[j] += h
    report = dict(ranks=35*len(ref),mismatches=mismatches)
    for name,total,h in zip(("first","high","low"),totals,radii,strict=True):
        lo,hi = enclosure(total,h,p,True)
        report[name] = dict(pending=int(request_mask(lo,hi).sum()),
                            misses=int(np.sum((ref<lo)|(ref>hi))))
    return report


def measure(values,power,p,ref,labels,rate):
    logs = []
    def invoke(v,d,model,cap):
        status,ledger = run(v,d,model,cap)
        logs.append(ledger)
        return status,ledger
    result = replay(values,power,p,ref,rate,labels,invoke)
    keys = ("low","after_high","requests","status","floor","secured")
    result.update({k:sum(t[k] for t in logs) for k in keys})
    result.update(violations=sum(int(t["secured"]<t["floor"]) for t in logs),
                  waves=[sum(t["waves"]==w for t in logs) for w in range(3)])
    check(result["debit"]==28*len(ref)+result["requests"]+result["status"]+
          14*result["refined"]+28*result["low"]+280*result["exact"],"debit")
    return result


def gates(trials,previous):
    tests = {}
    for s,panels in trials.items():
        val = panels["real"]["rates"]["35"]
        baseline = previous["seeds"][s]["real"]["signed"]["35"]
        results = [row for panel in panels.values() for row in panel["rates"].values()]
        tests[s] = dict(coverage=val["coverage"]>=.99,fewer=val["abstain"]<baseline["abstain"],
                        contains=all(v["audit"][k]["misses"]==0 for v in panels.values()
                                     for k in ("first","high","low")),
                        ranks=all(v["audit"]["mismatches"]==0 for v in panels.values()),
                        exact=all(x["disagreements"]==0 for x in results),
                        hard=all(x["peak_per_row"]<=x["rate"] for x in results),
                        floor=all(x["violations"]==0 and x["secured"]>=x["floor"] for x in results))
    return dict(checks=tests,passed=all(all(c.values()) for c in tests.values()))


def evaluate(repo,relay,folder,work):
    observed,saved = bind(relay,folder)
    check(observed==json.loads((HERE/"frozen.json").read_text()),"binding")
    old = json.loads((PREVIOUS/"results.json").read_text())
    now = perf_counter()
    data = load(repo,"test")
    check(data.meta==old["corpus"] and not np.intersect1d(data.histories,saved["histories"]).size,
          "history drift")
    contract(data.x)
    rows,clock = {},dict(read=perf_counter()-now)
    for seed in SEEDS:
        start = perf_counter()
        s = str(seed)
        p = {k:x.astype(float) for k,x in extract(saved,seed,"mlp").items()}
        values = parts(data.x.astype(float),p)[1]
        _,power = bounds(p["w"])
        ref = sigmoid(readout(added(values),p)[0])
        _,remaining = audit_width(values,power,p,ref)
        rows[s] = {}
        for name,v,d,model,reference,labels in scenarios(values,power,p,ref,data.y,remaining[0]):
            report = audit(v,d,model,reference)
            prior = old["seeds"][s][name]
            check(report["first"]["pending"]==prior["audit"]["signed"]["initial"],"changed first")
            rates = {str(q):measure(v,d,model,reference,labels,q) for q in RATES}
            for q,trial in rates.items():
                check(all(trial[k]==prior["signed"][q][k] for k in ("steps","first","batches")),
                      "panel drift")
            rows[s][name] = dict(audit=report,rates=rates)
        clock[s] = perf_counter()-start
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    Path(work).write_text(json.dumps(clock,indent=1,sort_keys=True))
    return dict(corpus=data.meta,seeds=rows,gates=gates(rows,old))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
