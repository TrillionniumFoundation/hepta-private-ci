"""Task and tail evaluation for four narrow-wire encodings."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ...corpus import load
from ...fit import SEEDS
from ...model import check,sigmoid
from ...scoring import metrics,predict
from ..fit import extract
from ..tree import parts,quantized,readout
from .codecs import bounds,contract,encode_decode
from .lock import HERE,inputs


MODES = ("escape","coordinate","shared")


def describe(x):
    return dict(mean=float(np.mean(x)),p99=float(np.quantile(x,.99)),
                p999=float(np.quantile(x,.999)),maximum=float(np.max(x)))


def transmit(values,p,hi,mode):
    top,block = bounds(p["w"])
    root = values[0].copy()
    width = np.zeros(len(root),dtype=np.int64)
    error,worst = np.zeros_like(root),np.zeros(5)
    for i in range(1,8):
        got,n,tol,limit = encode_decode(values[i],top[i],block[i],hi[i-1],mode)
        root += got
        width += n
        error += tol
        worst += limit
    lipschitz = .25*np.abs(p["u"])@np.abs(p["r"])
    return sigmoid(readout(root,p)[0]),width,np.minimum(1.,error@lipschitz),min(1.,float(worst@lipschitz))


def trial(data,p,hi):
    q,details,elapsed = {},{},{}
    q["mlp"],elapsed["dense"] = predict(data.x,p,None,False)
    p = {k:v.astype(float) for k,v in p.items()}
    start = perf_counter()
    _,values = parts(data.x.astype(float),p)
    elapsed["local"] = perf_counter()-start
    ref = sigmoid(readout(values.sum(axis=0),p)[0])
    clips = (np.abs(values[1:])>hi[:,None,:]).sum(axis=(0,2))
    affected = clips>0
    check(affected.any() and not affected.all(),"missing tail")
    for name in ("clipped",*MODES):
        start = perf_counter()
        if name=="clipped":
            z,size,radius,n = quantized(values,p,hi,8)
            check(size==len(z)*35 and n==clips.sum(),"clipped packet")
            q[name] = sigmoid(z)
            width,worst = np.full(len(z),35),1.
        else:
            q[name],width,radius,worst = transmit(values,p,hi,name)
        elapsed[name] = perf_counter()-start
        expected = 35+4*clips if name=="escape" else np.full(len(width),35)
        check(np.array_equal(width,expected),"payload")
        err = np.abs(q[name]-ref)
        check(np.all(err<=radius+1e-12) and np.max(radius)<=worst+1e-12,"probability bound")
        details[name] = dict(payload=int(width.sum()),bytes_per_row=describe(width),
                error=describe(err),tail=describe(err[affected]),normal=describe(err[~affected]),
                radius=describe(radius),analytic=worst,flips=int(np.sum((q[name]>.5)!=(ref>.5))),
                clipped_steps=int(affected.sum()),clipped_coordinates=int(clips.sum()))
    rows,scores = {},{}
    for name,probability in q.items():
        rows[name],scores[name] = metrics(data,probability)
    return rows,dict(scores=scores,diagnostics=details),elapsed


def paired(rows):
    names = [(k,b) for k in MODES for b in ("mlp","clipped")]
    d = np.stack([rows[k]-rows[b] for k,b in names],axis=1)
    n = len(d)
    rng = np.random.default_rng(2412880)
    bootstrap = np.empty((4000,len(names),2))
    for j in range(0,len(bootstrap),32):
        sample = rng.integers(0,n,(32,n))
        count = np.stack([np.bincount(v,minlength=n) for v in sample])
        bootstrap[j:j+32] = (count@d.reshape(n,-1)).reshape(32,len(names),2)/n
    out = {k:{} for k in MODES}
    for j,(k,b) in enumerate(names):
        out[k][b] = {tag:[float(d[:,j,i].mean()),*np.quantile(bootstrap[:,j,i],[.025,.975]).tolist()]
                     for i,tag in enumerate(("brier","hit"))}
    return out


def checks(reports,pairs):
    gates = {}
    for k,limit in (("escape",.05),("shared",.08)):
        d = [s["diagnostics"][k] for s in reports.values()]
        budget = all(e["bytes_per_row"]["mean"]<=36 if k=="escape" else
                     e["bytes_per_row"]["maximum"]==e["bytes_per_row"]["mean"]==35 for e in d)
        decision = dict(budget=budget,maximum=max(e["error"]["maximum"] for e in d)<limit,
                        brier=pairs[k]["mlp"]["brier"][2]<.0005)
        gates[k] = dict(checks=decision,passed=all(decision.values()))
    return gates


def evaluate(repo,relay,folder,temp):
    frozen = json.loads((HERE/"frozen.json").read_text())
    previous = json.loads((HERE.parent/"results.json").read_text())
    observed,saved,archive = inputs(relay,folder)
    check(frozen==observed,"lock")
    start = perf_counter()
    data = load(repo,"test")
    contract(data.x)
    check(data.meta==previous["corpus"] and not np.intersect1d(data.histories,saved["histories"]).size,
          "exposure")
    clock = dict(read=perf_counter()-start)
    reports,steps = {},[]
    for s in SEEDS:
        k = str(s)
        rows,reports[k],clock[k] = trial(data,extract(saved,s,"mlp"),archive[k+"_limits"])
        check(reports[k]["scores"]["clipped"]==previous["seeds"][k]["scores"]["q8"] and
              reports[k]["scores"]["mlp"]==previous["seeds"][k]["scores"]["mlp"],"old risk")
        steps.append(rows)
    summary = {n:{tag:np.mean([v["scores"][n][tag] for v in reports.values()],axis=0).tolist()
                  for tag in ("brier","hit","halves","balanced")} for n in rows}
    pairs = paired({n:np.mean([x[n] for x in steps],axis=0) for n in rows})
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    Path(temp).write_text(json.dumps(clock,sort_keys=True,indent=1))
    return dict(previous=frozen["previous"],corpus=data.meta,paired=pairs,aggregate=summary,
                seeds=reports,gates=checks(reports,pairs))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
