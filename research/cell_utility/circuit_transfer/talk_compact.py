"""Compare active-mask training with partial output selection after training."""
from hashlib import sha256
from time import process_time_ns

import numpy as np

from talk_design import D, code, need
from talk_cover import MASK, OPTIONS, SUBSET, init, softmax

EPOCHS = (1,2,4,8)
MODES = ("full","matched","rescaled")


def encode(active, targets):
    idx = np.searchsorted(active,targets)
    need(np.array_equal(active[idx],targets))
    return idx


def solve(x, targets, active):
    idx = encode(active,targets)
    g = x.T@x
    g[np.arange(D-1),np.arange(D-1)] += 64
    b = np.zeros((len(active),D))
    np.add.at(b,idx,x)
    return np.linalg.solve(g,b.T)


def choices(scores, active, gains=None):
    best = active[np.argmax(scores,axis=1)]
    if gains is None:
        gains = scores @ SUBSET[np.ix_(active,OPTIONS[4])]
    return best, OPTIONS[4][np.argmax(gains,axis=1)]


def assess(actions, truth):
    best,selected = actions
    return dict(exact=int((best==truth).sum()),cover=int(((truth&selected)==truth).sum()),
                digest=sha256(np.column_stack(actions).astype("<u2").tobytes()).hexdigest())


def equivalent(x, z, y, truth, active):
    a,b = solve(x,y,MASK), solve(x,y,active)
    absent = np.setdiff1d(MASK,active)
    s,t = z@a,z@b
    need(not a[:,absent].any())
    weight = float(np.abs(a[:,active]-b).max())
    need(weight < 1e-10 and np.max(np.abs(t.sum(axis=1)-1)) < 1e-9)
    need(np.all(t.max(axis=1)>0))
    whole,small = choices(s,MASK), choices(t,active)
    margin = np.sort(t,axis=1)
    uncertainty = 2*np.max(np.abs(s[:,active]-t),axis=1)
    near = int(np.sum(margin[:,-1]-margin[:,-2] <= uncertainty))
    return dict(weights=weight,whole=assess(whole,truth),small=assess(small,truth),
                discord=[int((u!=v).sum()) for u,v in zip(whole,small)],
                near=near, outside=int((~np.isin(truth,active)).sum()))


def initialize(seed,mode,active):
    need(mode in MODES)
    rng = np.random.default_rng(seed)
    hidden = init(rng,D-1,48)
    output = init(rng,48,len(MASK))
    if mode != "full":
        output = output[:,active].copy()
        if mode == "rescaled":
            output *= ((48+len(MASK))/(48+len(active)))**.5
    return rng,[hidden,output]


def learn(x, targets, active, mode, seed):
    """Return checkpoints. Charge training CPU without test-set queries."""
    times,states = {},{}
    start = process_time_ns()
    rng,params = initialize(seed,mode,active)
    labels = targets if mode=="full" else encode(active,targets)
    m,v = [[np.zeros_like(p) for p in params] for _ in range(2)]
    step = 0
    spent = 0
    for epoch in range(1,max(EPOCHS)+1):
        order = rng.permutation(len(x))
        for i in range(0,len(x),256):
            ix = order[i:i+256]
            batch = x[ix]
            hidden = np.tanh(batch@params[0])
            act = np.column_stack((hidden,np.ones(len(batch))))
            err = softmax(act@params[1])
            err[np.arange(len(ix)),labels[ix]] -= 1
            err /= len(ix)
            grads = [batch.T@((err@params[1][:-1].T)*(1-hidden**2)),act.T@err]
            step += 1
            for p,a,b,g in zip(params,m,v,grads,strict=True):
                a *= .9
                a += .1*g
                b *= .999
                b += .001*g*g
                p -= .003*(a/(1-.9**step))/(np.sqrt(b/(1-.999**step))+1e-8)
        if epoch in EPOCHS:
            spent += process_time_ns()-start
            times[str(epoch)] = spent
            states[str(epoch)] = [p.copy() for p in params]
            start = process_time_ns()
    return states,times


def evaluate(a,b,x,active):
    hidden = np.tanh(x@a)
    return choices(softmax(np.column_stack((hidden,np.ones(len(x))))@b),active)


def classifier(x,z,y,truth,active,mode,seed):
    states,times = learn(x,y,active,mode,seed)
    result = {}
    for epoch,(a,b) in states.items():
        labels = MASK if mode=="full" else active
        t = process_time_ns()
        decision = evaluate(a,b,z,labels)
        elapsed = process_time_ns()-t
        if epoch=="8":
            times["serve"] = elapsed
        result[epoch] = assess(decision,truth)
        if mode=="full":
            filtered = evaluate(a,b[:,active],z,active)
            result[epoch]["filtered"] = assess(filtered,truth)
            result[epoch]["filter_changes"] = [int(np.sum(u!=v)) for u,v in zip(decision,filtered)]
    return result,times


def linear(x,z,y,truth,labels):
    t = process_time_ns()
    w = solve(x,y,labels)
    elapsed = process_time_ns()-t
    t = process_time_ns()
    folded = w @ SUBSET[np.ix_(labels,OPTIONS[4])]
    cost = process_time_ns()-t
    t = process_time_ns()
    decision = choices(z@w,labels,z@folded)
    service = process_time_ns()-t
    return assess(decision,truth),dict(fit=elapsed,fold=cost,serve=service)


def stats(x, labels, k):
    # Coordinates are dyadic. For the pinned design all sums are exact in binary64.
    scaled = x*k
    need(np.max(np.abs(scaled)) < 32 and np.array_equal(np.rint(scaled),scaled))
    need(len(x)*32**2 < 2**53)
    rhs = np.zeros((len(MASK),D))
    np.add.at(rhs,labels,scaled)
    return scaled.T@scaled,rhs.T


def restore(pair,k):
    g,b = pair
    active = np.flatnonzero(b[-1])
    need(np.all(b[-1]>=0) and not b[:,b[-1]==0].any())
    prior = np.eye(D)*64
    prior[-1,-1] = 0
    return np.linalg.solve(g/(k*k)+prior,b[:,active]/k),active


def removals(train, test, k):
    y,truth = code(train.y),code(test.y)
    total = stats(train.z,y,k)
    original = np.unique(y)
    output = []
    for shard in range(16):
        mask = train.file == shard
        part = stats(train.z[mask],y[mask],k)
        removed = tuple(a-b for a,b in zip(total,part))
        fresh = stats(train.z[~mask],y[~mask],k)
        need(all(np.array_equal(u,v) for u,v in zip(removed,fresh)))
        w,active = restore(removed,k)
        new,known = restore(fresh,k)
        need(np.array_equal(active,known) and np.array_equal(new,w))
        a,b = choices(test.z@w,active),choices(test.z@new,known)
        need(all(np.array_equal(u,v) for u,v in zip(a,b)))
        missing = np.setdiff1d(original,active)
        output.append(dict(lost=len(missing),targets=int(np.isin(truth,missing).sum()),
                           **assess(a,truth)))
    return output
