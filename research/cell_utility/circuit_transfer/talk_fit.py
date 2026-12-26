"""Predict the remaining annotated tool set with no access to future text."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

import numpy as np

from talk_design import N, D, TIMES, assemble, code, limits, need

SEEDS = (41, 83, 127)


def ridge(x, rhs, *, moments=False):
    gram = x.T@x
    gram[np.arange(D-1), np.arange(D-1)] += 64
    return np.linalg.solve(gram, rhs if moments else x.T@rhs)


def init(rng, n, m):
    scale = (6/(n+m))**.5
    return np.vstack((rng.uniform(-scale,scale,(n,m)),np.zeros((1,m))))


def adam(x, y, width, seed):
    rng = np.random.default_rng(seed)
    params = ([init(rng,D-1,width),init(rng,width,N)] if width else [init(rng,D-1,N)])
    m,v = [[np.zeros_like(p) for p in params] for _ in range(2)]
    step = 0
    for _ in range(8):
        order = rng.permutation(len(x))
        for i in range(0,len(x),256):
            ix = order[i:i+256]
            batch = x[ix]
            if width:
                hidden = np.tanh(batch@params[0])
                active = np.column_stack((hidden,np.ones(len(batch))))
            else:
                active = batch
            out = 1/(1+np.exp(np.clip(-active@params[-1],-700,700)))
            err = (out-y[ix])/len(batch)
            grads = [active.T@err]
            if width:
                grads.insert(0,batch.T@((err@params[-1][:-1].T)*(1-hidden**2)))
            step += 1
            for p, a, b, g in zip(params,m,v,grads,strict=True):
                a *= .9
                a += .1*g
                b *= .999
                b += .001*g*g
                p -= .003*(a/(1-.9**step))/(np.sqrt(b/(1-.999**step))+1e-8)
    return params


def read(params, x):
    if len(params) == 2:
        x = np.column_stack((np.tanh(x@params[0]),np.ones(len(x))))
    return 1/(1+np.exp(np.clip(-x@params[-1],-700,700)))


def metrics(target, chosen, scores):
    need(scores.shape == chosen.shape == target.shape and np.isfinite(scores).all())
    exact = np.all(chosen==target,axis=1)
    nonempty = np.any(target,axis=1)
    rank = np.argsort(np.argsort(-scores,axis=1,kind="stable"),axis=1)
    coverage = {}
    for b in (2,4,6):
        hit = ((rank < b)|~target).all(axis=1)
        coverage[str(b)] = [int(hit.sum()), int((hit&nonempty).sum()),
                            int(((rank<b)&target).sum())]
    return dict(exact=int(exact.sum()), active_exact=int((exact&nonempty).sum()),
                missed=int((target&~chosen).sum()), extra=int((chosen&~target).sum()),
                selected=int(chosen.sum()), covered=coverage,
                choices=sha256(code(chosen).astype("<u2").tobytes()).hexdigest())


def examine(train, test, wrong):
    x, y = train.z, train.y
    mask = test.size>=4
    labels = test.y.astype(bool)
    clocks, outcomes = {}, {}
    def record(name, scores, choice=None):
        choice = scores>=.5 if choice is None else choice
        outcomes[name] = dict(all=metrics(labels,choice,scores),
                              common=metrics(labels[mask],choice[mask],scores[mask]))
    def timed(name, fn):
        t,c = perf_counter_ns(), process_time_ns()
        params = fn()
        clocks[name] = [perf_counter_ns()-t,process_time_ns()-c]
        return params
    majority = int(np.argmax(np.bincount(code(y),minlength=1<<N)))
    manual = np.broadcast_to((majority & (1<<np.arange(N)))!=0,labels.shape)
    record("prior",np.broadcast_to(y.mean(axis=0),labels.shape),manual)
    for label, target, mixed in [("set",y,False)]+([] if wrong is None else [
            ("count",train.count,False),("mixed",wrong[0],True),("mixed_once",wrong[1],True)]):
        w = timed(label,lambda:ridge(x,target,moments=mixed))
        record(label,test.z@w)
    for seed in SEEDS:
        for width in (0,48):
            key = f"bp{width}_{seed}"
            params = timed(key,lambda:adam(x,y,width,seed))
            record(key,read(params,test.z))
    return dict(train=limits(train),test=limits(test),common=limits(test.keep(mask)),scores=outcomes),clocks


def study(folder):
    start, cpu = perf_counter_ns(),process_time_ns()
    a,b,wrong = assemble(folder)
    costs = {"load":[perf_counter_ns()-start,process_time_ns()-cpu]}
    scores = {}
    for k in TIMES:
        scores[str(k)],costs[str(k)] = examine(a[k],b[k],wrong if k==1 else None)
    return scores,costs


def wire(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n"


if __name__ == "__main__":
    r,t = study(sys.argv[1])
    Path(sys.argv[2]).write_text(wire(t))
    print(wire(r),end="")
