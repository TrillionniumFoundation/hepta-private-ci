"""Reopen the same corpus for cost tests. Synthetic stress panels have no task labels."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ......corpus import load
from ......fit import SEEDS
from ......model import check,sigmoid
from .....fit import extract
from .....tree import parts,readout
from ....codecs import bounds,contract
from ...verifier import interval,request_mask
from ..codec import first,refine
from .lock import HERE,freeze
from .protocol import ABSTAIN,conditional_cap,packet_ceiling,run


RATES = (38,40,48,64,140)
BATCH = 512


def added(x):
    total = x[0].copy()
    for t in x[1:]:
        total += t
    return total


def audit_width(values,power,p,ref):
    centers,radii,_ = first(values,power)
    gain = .25*(np.ones(5)@np.abs(p["u"])@np.abs(p["r"]))
    half = power[1:].sum()/126.
    info = dict(max_half=float(half),gain=float(gain),ties=int((ref==.5).sum()))
    prior = np.ones(len(ref),bool)
    for stage,divisor in (("initial",1),("byte",256)):
        if divisor>1:
            _,_,outside = refine(values,centers,radii,prior,8)
            check(outside==0,"numerical clipping")
        r = radii[:,prior].sum(axis=0)
        lo,hi = interval(added(centers[:,prior]),r,p)
        width = hi-lo
        pending = request_mask(lo,hi)
        local = ref[prior]
        margin = np.abs(local-.5)
        check(np.all((local>=lo)&(local<=hi)) and np.all(margin[pending]<=width[pending]),"margin")
        check(np.all(r<=half/divisor+1e-12) and
              np.all(width<=2*r[:,0]*gain+1e-10),"width")
        info[stage] = dict(theory=float(min(1.,2*half*gain/divisor)),observed=float(width.max()),
                           rows=len(width),pending=int(pending.sum()),
                           max_pending_margin=float(margin[pending].max(initial=0.)))
        prior[prior] = pending
    return info,np.flatnonzero(prior)


def replay(values,power,p,ref,rate,labels=None,protocol=run):
    logs = []
    n = len(ref)
    status = np.full(n,ABSTAIN)
    peak = 0.
    for start in range(0,n,BATCH):
        stop = min(start+BATCH,n)
        size = stop-start
        action,entry = protocol(values[:,start:stop],power,p,rate*size)
        check(entry["accepted"] and entry["debit"]<=rate*size,"admission")
        check(len(action)==size and np.isin(action,(0,1,ABSTAIN)).all(),"action")
        check(entry["abstain"]==entry["first"]-entry["refined"]+entry["remaining"]-entry["exact"]
              ==int((action==ABSTAIN).sum()),"abstention")
        logs.append(entry)
        status[start:stop] = action
        peak = max(peak,entry["debit"]/size)
    sent = status!=ABSTAIN
    errors = int(np.sum(status[sent]!=(ref[sent]>.5)))
    sums = {k:sum(row[k] for row in logs)
            for k in ("debit","first","refined","remaining","exact","abstain")}
    out = dict(**sums,steps=n,rate=rate,coverage=float(sent.mean()),disagreements=errors,
               batches=len(logs),mean=sums["debit"]/n,peak_per_row=peak,
               peak_debit=max(row["debit"] for row in logs),
               peak_abstain=max(row["abstain"] for row in logs))
    if labels is not None:
        out["classes"] = {str(i):dict(steps=int(np.sum(labels==i)),
                                      abstain=int(np.sum((labels==i)&~sent))) for i in (0,1)}
    return out


def scenarios(values,power,p,ref,labels,idx,rate,protocol=run):
    real = replay(values,power,p,ref,rate,labels,protocol)
    repeated = np.full(BATCH,idx)
    stress = dict(repeated=replay(values[:,repeated],power,p,ref[repeated],rate,protocol=protocol))
    flat = {k:np.zeros_like(v) if k in ("b","c","o") else v for k,v in p.items()}
    stress["ties"] = replay(np.zeros((8,BATCH,5)),power,flat,np.full(BATCH,.5),rate,protocol=protocol)
    for name in ("repeated","ties"):
        test = stress[name]
        check(test["first"]==BATCH and test["remaining"]==test["refined"],"stress")
    for name,sl in (("early",slice(64)),("late",slice(-64,None))):
        # Only complete batches. Substitute the same unresolved position at
        # the front or back. No synthetic label enters accounting.
        indices = np.arange(len(ref)//BATCH*BATCH).reshape(-1,BATCH)
        indices[:,sl] = idx
        take = indices.ravel()
        stress[name] = replay(values[:,take],power,p,ref[take],rate,protocol=protocol)
    return dict(real=real,stress=stress)


def gates(rows):
    tests = {}
    for s,trial in rows.items():
        v = trial["rates"]["40"]["real"]
        panels = [x for row in trial["rates"].values() for x in (row["real"],*row["stress"].values())]
        tests[s] = dict(coverage=v["coverage"]>=.99,
                        exact=all(x["disagreements"]==0 for x in panels),
                        hard=all(x["peak_per_row"]<=x["rate"] for x in panels))
    return dict(checks=tests,passed=all(all(c.values()) for c in tests.values()))


def evaluate(repo,relay,folder,work):
    observed,saved = freeze(relay,folder)
    check(observed==json.loads((HERE/"frozen.json").read_text()),"binding")
    old = json.loads((HERE.parent/"results.json").read_text())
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
        widths,remaining = audit_width(values,power,p,ref)
        prior = old["seeds"][s]["byte"]
        check(len(remaining)==prior["exact"]>0 and
              widths["initial"]["pending"]==prior["initial_requests"],"prior counts")
        reports = {str(q):scenarios(values,power,p,ref,data.y,remaining[0],q) for q in RATES}
        for record in reports.values():
            check(record["real"]["first"]==prior["initial_requests"],"changed trigger")
        rows[s] = dict(widths=widths,rates=reports)
        clock[s] = perf_counter()-start
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    Path(work).write_text(json.dumps(clock,indent=1,sort_keys=True))
    example = dict(n=BATCH,first_rate=.1,exact_rate=.001,delta=.01)
    return dict(corpus=data.meta,seeds=rows,gates=gates(rows),hypothetical=dict(**example,
                bytes=conditional_cap(**example)),worst=packet_ceiling(BATCH,BATCH,BATCH))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
