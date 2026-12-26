"""Audit every uncapped enclosure, then reapply the two-wave policy on fixed panels."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import SEEDS
from ..model import check,sigmoid
from ..reduction.fit import extract
from ..reduction.tree import parts,readout
from ..reduction.range.codecs import bounds,contract
from ..reduction.range.decision.verifier import request_mask
from ..reduction.range.decision.refine.budget.protocol import reserve
from ..reduction.range.decision.refine.budget.scoring import BATCH,added,audit_width,replay
from .codec import allocation,enclosure,rank,receive,refined,send
from .lock import FLOOR,HERE,freeze
from .protocol import run


RATES = (32,35,40)
POLICIES = {"ordinary":False,"signed":True}


def audit(values,power,p,ref):
    width = allocation(p)
    n = len(ref)
    stages = {}
    x,y = values[0].copy(),values[0].copy()
    h,k = np.zeros_like(x),np.zeros_like(y)
    for i in range(1,8):
        center,half = receive(send(values[i],power[i],width),power[i],n,width)
        x += center
        h += half
        extra = rank(values[i],center,half)
        fine,small = refined(extra,center,half)
        y += fine
        k += small
        check(np.all(np.abs(values[i]-center)<=half+1e-12) and
              np.all(np.abs(values[i]-fine)<=small+1e-12),"coordinate")
    for name,tight in POLICIES.items():
        lo,hi = enclosure(x,h,p,tight)
        mask = request_mask(lo,hi)
        lower,upper = enclosure(y[mask],k[mask],p,tight)
        remaining = request_mask(lower,upper)
        inside = (lo<=ref)&(ref<=hi)
        inside[mask] &= (lower<=ref[mask])&(ref[mask]<=upper)
        stages[name] = dict(initial=int(mask.sum()),full=int(remaining.sum()),
                            misses=int((~inside).sum()),peak=float((hi-lo).max(initial=0.)))
    return dict(width=width.tolist(),steps=n,ties=int(np.count_nonzero(ref==.5)),**stages)


def measure(values,power,p,ref,labels,rate,tight):
    logs = []
    def invoke(v,d,model,cap):
        status,ledger = run(v,d,model,cap,tight)
        logs.append(ledger)
        return status,ledger
    result = replay(values,power,p,ref,rate,labels,invoke)
    result.update({k:sum(t[k] for t in logs) for k in ("requests","status","floor","secured")})
    result.update(violations=sum(int(t["secured"]<t["floor"]) for t in logs),
                  waves=[sum(t["waves"]==w for t in logs) for w in range(3)])
    check(result["debit"]==28*len(ref)+result["requests"]+result["status"]+
          35*result["refined"]+280*result["exact"],"debit")
    return result


def scenarios(values,power,p,ref,labels,idx):
    yield "real",values,power,p,ref,labels
    flat = {k:np.zeros_like(v) if k in ("b","c","o") else v for k,v in p.items()}
    yield "ties",np.zeros((8,BATCH,5)),power,flat,np.full(BATCH,.5),None
    repeated = np.full(BATCH,idx)
    yield "repeated",values[:,repeated],power,p,ref[repeated],None
    for name,sl in (("early",slice(64)),("late",slice(-64,None))):
        take = np.arange(len(ref)//BATCH*BATCH).reshape(-1,BATCH)
        take[:,sl] = idx
        ix = take.ravel()
        yield name,values[:,ix],power,p,ref[ix],None


def gates(trials):
    tests = {}
    for s,panels in trials.items():
        normal = panels["real"]
        v = normal["signed"]["35"]
        rows = [val for trial in panels.values() for k in POLICIES for val in trial[k].values()]
        tests[s] = dict(coverage=v["coverage"]>=.99,
                        fewer=normal["audit"]["signed"]["initial"]<normal["audit"]["ordinary"]["initial"],
                        contains=all(trial["audit"][k]["misses"]==0 for trial in panels.values()
                                     for k in POLICIES),
                        exact=all(x["disagreements"]==0 for x in rows),
                        hard=all(x["peak_per_row"]<=x["rate"] for x in rows),
                        floor=all(x["violations"]==0 and x["secured"]>=x["floor"] for x in rows))
    return dict(checks=tests,passed=all(all(c.values()) for c in tests.values()))


def evaluate(repo,relay,folder,work):
    observed,saved = freeze(relay,folder)
    check(observed==json.loads((HERE/"frozen.json").read_text()),"binding")
    old = json.loads((FLOOR/"results.json").read_text())
    now = perf_counter()
    data = load(repo,"test")
    check(data.meta==old["corpus"] and not np.intersect1d(data.histories,saved["histories"]).size,
          "history drift")
    contract(data.x)
    rows,clock,baseline = {},dict(read=perf_counter()-now),{}
    for seed in SEEDS:
        start = perf_counter()
        s = str(seed)
        p = {k:x.astype(float) for k,x in extract(saved,seed,"mlp").items()}
        values = parts(data.x.astype(float),p)[1]
        _,power = bounds(p["w"])
        ref = sigmoid(readout(added(values),p)[0])
        _,remaining = audit_width(values,power,p,ref)
        check(all(reserve(min(BATCH,len(ref)-j),35*min(BATCH,len(ref)-j))[1]<0
                  for j in range(0,len(ref),BATCH)),"admission")
        baseline[s] = {"35":dict(accepted=0,debit=0,abstain=len(ref)),
                       "40":old["seeds"][s]["spread"]["40"]["real"]}
        rows[s] = {}
        for name,v,d,model,reference,labels in scenarios(values,power,p,ref,data.y,remaining[0]):
            panel = dict(audit=audit(v,d,model,reference))
            for policy,tight in POLICIES.items():
                panel[policy] = {}
                for q in RATES:
                    trial = measure(v,d,model,reference,labels,q,tight)
                    check(trial["first"]==panel["audit"][policy]["initial"],"changed stage")
                    panel[policy][str(q)] = trial
            rows[s][name] = panel
        clock[s] = perf_counter()-start
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    Path(work).write_text(json.dumps(clock,indent=1,sort_keys=True))
    return dict(corpus=data.meta,seeds=rows,baseline=baseline,gates=gates(rows))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
