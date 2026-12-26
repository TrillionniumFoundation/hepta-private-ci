"""Exploratory, matched Gaussian readouts, Cholesky insertions, and no BP.

Compares raw inputs, full transmitted histories, tangent and excited controls
on the same panels. No holdout-dependent hyperparameters. The kernel model
retains training keys. It is a separate capacity regime from a 32x10 head.
"""
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import cho_solve, cholesky, solve_triangular
from scipy.spatial.distance import cdist
from experiment import load_data, SEEDS
import flow


def kernel(a, b, scale):
    return np.exp(-cdist(a,b,"sqeuclidean") / scale)


def features(x, method, p):
    if method == "raw":
        return x.reshape(len(x), -1)
    kind = method if method in flow.KINDS else "hx"
    wire = flow.run(kind,p,x)[3]["wire"]
    if method == "pooled":
        return np.c_[wire.mean(1),wire[:,-1]]
    if method == "margins":
        wire = (.25/.65)*(wire-.35*np.pad(wire[:,:-1],((0,0),(1,0),(0,0))))
    return wire.reshape(len(x), -1)


def append(L, coeff, old, new, ynew, scale, reg):
    """Exact block Cholesky insertion, keeping the original representation and scale."""
    B = kernel(old,new,scale)
    D = kernel(new,new,scale) + reg*np.eye(len(new))
    v = solve_triangular(L, B, lower=True)
    S = cholesky(D-v.T@v, lower=True)
    bottom = cho_solve((S,True), ynew-B.T@coeff)
    top = coeff-solve_triangular(L.T, v@bottom, lower=False)
    return np.vstack([top,bottom]), S


def run(data, method, seed):
    x,y,_ = data[0]
    n = len(x)
    start = time.perf_counter()
    cpu = time.thread_time()
    p = flow.init("hx",x.shape[-1],16,10,np.random.default_rng(seed)) if method!="raw" else None
    f = features(x,method,p)
    targets = np.eye(10)[y]
    reg = .05
    scale = 2*np.var(f,axis=0).sum()
    K = kernel(f,f,scale)
    L = cholesky(K+reg*np.eye(n), lower=True)
    coef = cho_solve((L,True),targets)
    train_s = time.perf_counter()-start
    r = dict(data_n=n, seed=seed, method=method, scale=scale, reg=reg,
             feature_width=f.shape[1], train_s=train_s,
             deploy_floats=int(f.size+coef.size+1+(sum(p[k].size for k in ("w","win","b")) if p else 0)))
    for key,(xx,yy,gg) in zip(("dev","test"),data[1:]):
        pred = kernel(features(xx,method,p), f, scale) @ coef
        ok = (pred.argmax(1)==yy)
        r[key] = dict(acc=ok.mean(), correct=np.packbits(ok).tobytes().hex())
        if gg is not None:
            r[key]["speaker"] = {s:float(ok[gg==s].mean()) for s in np.unique(gg)}
    r["cpu_s"] = time.thread_time()-cpu
    r["total_s"] = time.perf_counter()-start
    # Reorder the training set, simulate the last 16 arriving as a block.
    # The distance scale is fixed before the comparison and common to both solutions.
    perm = np.random.default_rng(seed+700).permutation(n)
    f, targets = f[perm], targets[perm]
    old, new = f[:-16], f[-16:]
    old_L = cholesky(kernel(old,old,scale)+reg*np.eye(n-16), lower=True)
    old_c = cho_solve((old_L,True),targets[:-16])
    start = time.perf_counter()
    new_c, S = append(old_L,old_c,old,new,targets[-16:],scale,reg)
    r["update_s"] = time.perf_counter()-start
    r["max_update_error"] = float(abs(new_c-coef[perm]).max())
    r["min_pivot"] = float(np.min(np.diag(S)))
    assert r["max_update_error"] < 2e-10
    return r


if __name__ == "__main__":
    result = {}
    for task in ("digits","audio"):
        data = load_data(task)
        names = ["raw","pooled","hx","linear","excitable","margins","leak"]
        records = []
        for seed in SEEDS:
            for name in np.random.default_rng(seed).permutation(names):
                records.append(run(data,str(name),seed))
        result[task] = records
        for name in names:
            runs = [r for r in records if r["method"]==name]
            print(task, name, np.mean([r["test"]["acc"] for r in runs]),
                  np.median([r["total_s"] for r in runs]), runs[0]["deploy_floats"], flush=True)
    Path("direct_readout.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
