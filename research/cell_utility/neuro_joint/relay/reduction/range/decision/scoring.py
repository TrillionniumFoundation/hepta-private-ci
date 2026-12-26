"""Measure replay decisions against a fixed unquantized double-precision sum."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ....corpus import load
from ....fit import SEEDS
from ....model import check,sigmoid
from ....scoring import metrics,predict
from ...fit import extract
from ...tree import parts,readout
from ..codecs import bounds,contract
from .lock import HERE,freeze
from .verifier import coarse,dispatch,interval,request_bytes,request_mask,retry


def trial(data,p):
    log = {}
    dense,log["dense"] = predict(data.x,p,None,False)
    p = {k:v.astype(float) for k,v in p.items()}
    _,power = bounds(p["w"])
    start = perf_counter()
    _,values = parts(data.x.astype(float),p)
    log["local_terms"] = perf_counter()-start
    exact = values[0].copy()
    for v in values[1:]:
        exact += v
    ref = sigmoid(readout(exact,p)[0])
    start = perf_counter()
    root,r,initial = dispatch(values,power)
    check(initial==len(ref)*35,"initial")
    approx = sigmoid(readout(root,p)[0])
    log["initial"] = perf_counter()-start
    def scores(q):
        error = np.abs(q-ref)
        return dict(**metrics(data,q)[1],mean_error=float(error.mean()),max_error=float(error.max()),
                    disagreements=int(np.count_nonzero((q>.5)!=(ref>.5))),
                    versus_float32=int(np.count_nonzero((q>.5)!=(dense>.5))),
                    ties=int((q==.5).sum()))
    results = dict(dense=scores(dense),unpacked=scores(ref),initial=scores(approx))
    masks = {}
    for k,fn in (("interval",interval),("coarse",coarse)):
        start = perf_counter()
        low,high = fn(root,r,p)
        mask = request_mask(low,high)
        masks[k] = mask
        got,ask,responses = retry(values,root,mask,p)
        log[k] = perf_counter()-start
        m = int(mask.sum())
        check(ask==m*7 and responses==m*280,"replay traffic")
        check(np.array_equal(got[mask],ref[mask]) and np.array_equal(got[~mask],approx[~mask]),
              "replay or acceptance mismatch")
        extra = request_bytes(mask,512)
        n = len(ref)
        payload = initial+ask+responses
        results[k] = dict(**scores(got),misses=int(np.sum((ref<low)|(ref>high))),
            requests=m,by_class=[dict(label=i,total=int((data.y==i).sum()),
                                       requested=int(np.sum(mask&(data.y==i))),
                                       rate=float(mask[data.y==i].mean())) for i in range(2)],
            by_steps=float(mask.mean()),initial=initial,reverse=ask,reply=responses,
            payload=payload,average=payload/n,maximum=35+287*int(m>0),bitmap_reverse=extra,
            bitmap_average=(initial+responses+extra)/n,
            triggered_misses=int(np.sum(mask&((approx>.5)!=(ref>.5)))))
    results["interval_extra"] = int(np.sum(masks["interval"]&~masks["coarse"]))
    return results,log


def gates(records):
    out = {}
    for k,v in records.items():
        main = v["interval"]
        out[k] = dict(complete=main["disagreements"]==0,contains=main["misses"]==0,
                      budget=main["average"]<140,requests=main["requests"]<v["coarse"]["requests"])
    return dict(seeds=out,passed=all(all(x.values()) for x in out.values()))


def evaluate(repo,relay,folder,work):
    frozen = json.loads((HERE/"frozen.json").read_text())
    observed,saved = freeze(relay,folder)
    check(frozen==observed,"program drift")
    previous = json.loads((HERE.parent/"results.json").read_text())
    start = perf_counter()
    data = load(repo,"test")
    check(data.meta==previous["corpus"] and not np.intersect1d(data.histories,saved["histories"]).size,
          "wrong test")
    contract(data.x)
    rec,clock = {},dict(read=perf_counter()-start)
    for s in SEEDS:
        k = str(s)
        rec[k],clock[k] = trial(data,extract(saved,s,"mlp"))
        for name,value in previous["seeds"][k]["scores"]["shared"].items():
            check(rec[k]["initial"][name]==value,"message drift")
    totals = {}
    for group in ("dense","unpacked","initial","interval","coarse"):
        a = [v[group] for v in rec.values()]
        totals[group] = {tag:float(np.mean([v[tag] for v in a]))
                         for tag in ("brier","hit","balanced","mean_error")}
        totals[group].update(max_error=max(v["max_error"] for v in a),
                            disagreements=sum(v["disagreements"] for v in a))
        if group in ("interval","coarse"):
            totals[group].update(requests=sum(v["requests"] for v in a),
                      average=float(np.mean([v["average"] for v in a])),
                      bitmap_average=float(np.mean([v["bitmap_average"] for v in a])))
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    Path(work).write_text(json.dumps(clock,sort_keys=True,indent=1))
    return dict(corpus=data.meta,previous=previous["previous"],seeds=rec,summary=totals,gates=gates(rec))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
