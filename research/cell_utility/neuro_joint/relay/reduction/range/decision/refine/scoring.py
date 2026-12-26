"""Refine only cells that remain inconclusive, retaining the original exact vector."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from .....corpus import load
from .....fit import SEEDS
from .....model import check,sigmoid
from .....scoring import metrics
from ....fit import extract
from ....tree import parts,readout
from ...codecs import bounds,contract
from ..verifier import interval,request_bytes,request_mask,retry
from .codec import first,refine
from .lock import HERE,bind


VARIANTS = dict(byte=(8,),short=(3,),twice=(3,3))


def test_box(centers,half,p,ref,mask):
    # For offline coverage checks evaluate all positions. Inactive rows
    # keep their prior center and are never queried again.
    total = centers[0].copy()
    for x in centers[1:]:
        total += x
    lo,hi = interval(total,half.sum(axis=0),p)
    pending = request_mask(lo,hi)
    check(not np.any(pending&~mask),"accepted position changed")
    misses = int(np.count_nonzero((lo>ref)|(hi<ref)))
    return total,pending,misses


def bitmap(previous,mask):
    check(not np.any(mask&~previous),"mask scope")
    return request_bytes(mask[previous],512)


def simulate(p,values,power,ref,widths):
    n = len(ref)
    centers,half,initial = first(values,power)
    previous = np.ones(n,bool)
    total,mask,misses = test_box(centers,half,p,ref,previous)
    approximate = sigmoid(readout(total,p)[0])
    flips = (approximate>.5)!=(ref>.5)
    start = int(mask.sum())
    triggered = int(flips[mask].sum())
    logs = []
    cost = alternative = initial
    peak = 35
    rounds = n
    for bits in widths:
        selected = int(mask.sum())
        request = bitmap(previous,mask)
        ask,reply,clips = refine(values,centers,half,mask,bits)
        check(ask==7*selected and reply==selected*7*((5*bits+7)//8),"price")
        previous = mask
        total,mask,failed = test_box(centers,half,p,ref,previous)
        misses += failed
        cost += ask+reply
        peak += 7+7*((5*bits+7)//8)
        alternative += request+reply
        rounds += 2*selected
        logs.append(dict(bits=bits,active=selected,after=int(mask.sum()),ask=ask,reply=reply,
                         bitmap=request,misses=failed,outside=clips))
    pending = int(mask.sum())
    request = bitmap(previous,mask)
    q,ask,reply = retry(values,total,mask,p)
    check(np.array_equal(q[mask],ref[mask]) and ask==7*pending and reply==280*pending,"exact reply")
    cost += ask+reply
    alternative += request+reply
    return q,dict(steps=n,initial=initial,initial_requests=start,stages=logs,
                  exact=pending,ask=ask,reply=reply,bitmap=request,payload=cost,bitmap_payload=alternative,
                  mean=cost/n,bitmap_mean=alternative/n,peak=peak+287,rounds=(rounds+2*pending)/n,
                  max_rounds=3+2*len(widths),misses=misses,
                  initial_errors=int(flips.sum()),initial_triggered_errors=triggered,
                  errors=int(np.sum((q>.5)!=(ref>.5))),max_error=float(np.abs(q-ref).max()))


def gates(report):
    checks = {}
    for k,rows in report.items():
        v = rows["byte"]
        checks[k] = dict(payload=v["mean"]<40 and v["bitmap_mean"]<40,exact=v["errors"]==0,
                         contains=v["misses"]==0,fewer=v["exact"]<v["initial_requests"])
    return dict(checks=checks,passed=all(all(c.values()) for c in checks.values()))


def evaluate(repo,relay,folder,work):
    observed,saved = bind(relay,folder)
    lock = json.loads((HERE/"frozen.json").read_text())
    check(observed==lock,"binding")
    old = json.loads((HERE.parent/"results.json").read_text())
    start = perf_counter()
    data = load(repo,"test")
    check(data.meta==old["corpus"] and not np.intersect1d(data.histories,saved["histories"]).size,
          "history drift")
    contract(data.x)
    results,clock = {},dict(read=perf_counter()-start)
    for seed in SEEDS:
        s = str(seed)
        p = {k:x.astype(float) for k,x in extract(saved,seed,"mlp").items()}
        values = parts(data.x.astype(float),p)[1]
        _,power = bounds(p["w"])
        exact = values[0].copy()
        for t in values[1:]:
            exact += t
        ref = sigmoid(readout(exact,p)[0])
        results[s],clock[s] = {},{}
        prior = old["seeds"][s]
        for k,widths in VARIANTS.items():
            start = perf_counter()
            prob,v = simulate(p,values,power,ref,widths)
            clock[s][k] = perf_counter()-start
            check(v["initial_requests"]==prior["interval"]["requests"] and
                  v["initial_errors"]==prior["initial"]["disagreements"],"first round")
            results[s][k] = dict(**v,**metrics(data,prob)[1])
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    Path(work).write_text(json.dumps(clock,indent=1,sort_keys=True))
    summary = {}
    for name in VARIANTS:
        rows = [x[name] for x in results.values()]
        summary[name] = {k:float(np.mean([v[k] for v in rows]))
                         for k in ("mean","bitmap_mean","rounds","brier","hit","balanced")}
        summary[name].update({k:sum(v[k] for v in rows) for k in ("errors","misses","exact")})
    return dict(corpus=data.meta,previous=old["previous"],seeds=results,summary=summary,gates=gates(results))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
