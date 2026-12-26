"""A rejection threshold estimated from disjoint development negatives."""
from collections import Counter
import json
import math
import sys

import numpy as np

from moments import native, quantize, solve
from prefix import Q, root
from .intent import LABELS, OID, basis, label, read, report


def cutoff(calibration):
    n = len(calibration)
    rank = math.ceil(95*(n+1)/100)
    if n < 19:
        raise ValueError("small sample")
    return max(0,int(np.sort(calibration)[rank-1]))


def classify(scores,threshold):
    targets = scores[:,:3]
    winner = targets.argmax(axis=1)
    best = targets.max(axis=1)
    delta = best - scores[:,3:].max(axis=1)
    unique = (targets==best[:,None]).sum(axis=1)==1
    return np.where(unique & (delta>threshold),winner,3),delta


def infer(x,y,n_out,balanced,z,binary):
    obs = np.ones(len(y))
    if balanced:
        counts = np.bincount(y,minlength=n_out)
        obs = len(y)/n_out/counts[y]
    design = x.T*obs
    w = quantize(solve(design @ x,design @ np.eye(n_out)[y]))
    expect = np.c_[z,np.full(len(z),Q)]@np.array(w).T
    expect = np.sign(expect)*(np.abs(expect)//Q)
    for j in range(0,n_out,16):
        for i in range(0,len(z),1024):
            result = native(binary,dict(rows=w[j:j+16],features=z[i:i+1024].tolist(),
                                        encoder=root(["intent-gate",OID])))
            if not np.array_equal(result["logits"],expect[i:i+1024,j:j+16]):
                raise ValueError("Rust disagreement")
    return expect,root(w)


def fit(path,binary):
    dev,ev,stats = read(path)
    cal = sorted((r for r in dev if label(r[1])==3),key=lambda r:root(["gate-cal",r[0]]))[:512]
    skip = set(cal)
    available = [r for r in dev if r not in skip]
    names = list(LABELS)+sorted({k for _,k in available if k not in LABELS})
    if len(names)!=27 or len(cal)!=512 or set(ev) & skip:
        raise ValueError("bad cohort")
    cohorts = [sorted([i for i,(_,c) in enumerate(available) if c==k],
                      key=lambda i:root(["gate-train",available[i][0]])) for k in names]
    [(_,x,z)] = [v for v in basis([s for s,_ in available],[s for s,_ in cal+ev]) if v[0]=="svd"]
    z = np.rint(z*Q).astype(np.int64)
    x = np.c_[np.rint(x*Q)/Q,np.ones(len(x))]
    y = np.array([label(k) for _,k in ev])
    types = np.array([k for _,k in ev])
    report_all = dict(split=stats,development=len(x),calibration=len(cal),
                      train_counts={k:len(c) for k,c in zip(names,cohorts)},settings={})
    for quota in (4,16,64):
        idx = sum((cohort[:quota] for cohort in cohorts),[])
        fine = np.array([names.index(available[i][1]) for i in idx])
        for kind in ("merged","balanced","fine"):
            t,n = (fine,27) if kind=="fine" else (np.minimum(fine,3),4)
            scores,model = infer(x[idx],t,n,kind=="balanced",z,binary)
            _,calm = classify(scores[:512],0)
            threshold = cutoff(calm)
            out = dict(rows=len(idx),model=model,q24=threshold,equal=int((calm==threshold).sum()),
                       calibration_above=int((calm>threshold).sum()))
            for variant,cut in (("original",0),("calibrated",threshold)):
                p,d = classify(scores[512:],cut)
                row = report(p,y,types)
                fractions = {k:float(np.mean(p[types==k]!=3)) for k,count in Counter(types).items()
                             if k not in LABELS and count>=20}
                worst = max(fractions,key=fractions.get)
                row.update(margin_ties=int((d==cut).sum()),worst=worst,
                           worst_rate=fractions[worst],outside_rates=fractions)
                out[variant] = row
            report_all["settings"][kind+"_"+str(quota)] = out
    return report_all


if __name__ == "__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
