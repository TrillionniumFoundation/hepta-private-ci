"""Compile equivalent quadratic edits, time full and cached updates, verify decisions."""
from time import perf_counter_ns as stamp
from pathlib import Path
import json
import os
import sys
import numpy as np
import protected as p
m = p.m
check = m.check
MODES = ("dense","triangle","factor")
OPS = tuple((a,b) for a in MODES for b in ("solve","bp"))
LEFT,RIGHT = np.triu_indices(64)
SCALE = np.where(LEFT==RIGHT,1.,2.)


def square(u):
    return u[:,LEFT]*u[:,RIGHT]


def cache(old):
    w = p.unit(old)
    eig,v = p.basis((w@w.T)**2)
    return w,v/np.sqrt(eig)


def build(x,y,prior,data,mode,method):
    u = p.unit(x)
    w,root = data
    parent = 2*prior
    target = np.eye(60)[y]-x@parent
    cross = (u@w.T)**2
    a = (cross@root)@root.T
    gram = (u@u.T)**2-a@cross.T
    c = p.fit((gram+gram.T)/2,target,method)
    centers = np.vstack((u,w))
    dual = np.vstack((c,-a.T@c))
    if mode=="factor":
        return parent,(centers,dual)
    if mode=="dense":
        return parent,(p.outer(centers).T@dual,)
    check(mode=="triangle")
    return parent,((square(centers).T@dual)*SCALE[:,None],)


def scores(q,model,mode):
    base,values = model
    if mode=="dense":
        return p.infer(q,base,values[0])
    output = []
    for i in range(0,len(q),256):
        batch = q[i:i+256]
        u = p.unit(batch)
        if mode=="factor":
            z = ((u@values[0].T)**2)@values[1]
        else:
            check(mode=="triangle")
            z = square(u)@values[0]
        output.append(batch@base+z)
    return np.vstack(output)


def summarize(times):
    return {k:np.median(v,axis=0).tolist() for k,v in times.items()}


def compare(base,supp,extra):
    x,y,old,prior,tests = p.setup(base,supp,extra)
    q = np.vstack([u for u,_,_ in tests.values()])
    baseline = json.loads((m.HOME/"protected.json").read_bytes())
    pre = p.protect(x,old)
    coef = p.fit(pre[3],np.eye(60)[y]-x@(2*prior),"solve")
    ref = p.infer(q,2*prior,p.compile_tensor(pre,coef))
    expected = m.top(ref)
    offset = 0
    for name,(inpt,truth,lang) in tests.items():
        hit = expected[offset:offset+len(inpt)]==truth
        check(np.bincount(lang[hit],minlength=10).tolist()==baseline["scores"][name]["solve"]["lang"])
        offset += len(inpt)
    meta,measure = {},{}
    for rep in range(-1,10):
        for mode,method in OPS if rep%2==0 else OPS[::-1]:
            key = mode+"/"+method
            start = stamp()
            frozen = cache(old)
            middle = stamp()
            model = build(x,y,prior,frozen,mode,method)
            built = stamp()
            outputs = scores(q,model,mode)
            choices = m.top(outputs)
            tested = stamp()
            single = []
            for j in range(32):
                a = stamp()
                action = m.top(scores(q[j:j+1],model,mode))
                single.append(stamp()-a)
                check(int(action[0])==int(expected[j]))
            cached = built-middle
            old_out = scores(old,model,mode)
            err = float(np.max(abs(outputs-ref)))
            drift = float(np.max(abs(old_out-old@(2*prior))))
            check(np.array_equal(m.top(old_out),m.top(old@(2*prior))))
            check(err<1e-8 and drift<1e-8 and np.array_equal(choices,expected))
            if rep<0:
                meta[key] = dict(cache_bytes=sum(z.nbytes for z in frozen),
                                 model_bytes=sum(z.nbytes for z in model[1])+model[0].nbytes,
                                 score_error=err,old_drift=drift)
                measure[key] = []
            else:
                measure[key].append([middle-start,cached,built-start,tested-built,
                                     tested-start,float(np.median(single))])
    return dict(shapes=meta,ns=measure,median_ns=summarize(measure),cases=len(q),anchors=len(old),
                prediction=m.digest(expected.tolist()),production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(compare(*map(Path,sys.argv[1:]))).decode())
