"""Three learning rules on exactly the same teacher choices. No simulator internals."""
from hashlib import sha256
from itertools import chain
from time import process_time_ns as cpu
from pathlib import Path
import sys

import numpy as np

from ticket_env import scenario,play,runtime,body,need

SEEDS = (541,542,543)
SHOTS = (1,4,16,64)
Q = 1<<24
D = 64


def key(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def demonstrate(api,n=64):
    buckets = [[] for _ in range(4)]
    for i in range(n*4):
        case = scenario("train",i)
        _,_,rows = play(api,case)
        buckets[i%4].append(rows)
    return buckets


def table(rows,pairs=True):
    """Stack (X'X, y'X) without the single global ridge prior."""
    if not rows:
        return np.zeros((D+1,D),"<i8")
    if pairs:
        design = [x[j].astype("<i8")-np.delete(x,j,axis=0).astype("<i8") for x,j in rows]
        x = np.concatenate(design).astype(float)
        y = np.ones(len(x),float)
    else:
        y = np.zeros(sum(len(x) for x,_ in rows))
        pos = 0
        for z,j in rows:
            y[pos+j] = 1
            pos += len(z)
        x = np.concatenate([x for x,j in rows]).astype(float)
    need(len(x)<2**30 and np.max(np.abs(x))<=1,"exact count")
    return np.vstack((x.T@x,y@x)).astype("<i8")


def ridge(stats):
    need(stats.shape==(D+1,D) and np.array_equal(stats[:-1],stats[:-1].T),"matrix")
    v = np.linalg.solve(stats[:D]+4*np.eye(D),stats[D])
    need(np.isfinite(v).all() and (np.abs(v)<8).all(),"range")
    return np.rint(Q*v).astype("<i8")


def subsets(parts):
    summed = sum(parts)
    result = {}
    for mask in range(16):
        add = np.zeros_like(summed)
        remove = summed.copy()
        for j,s in enumerate(parts):
            if mask>>j&1:
                add += s
            else:
                remove -= s
        need(np.array_equal(add,remove),"withdrawal")
        result[mask] = ridge(add)
    return result


def init(seed):
    g = np.random.default_rng(seed)
    return [g.normal(0,np.sqrt(2/D),(D,64)),np.zeros(64),
            g.normal(0,1/8,64),np.zeros(D)]


def forward(z,p):
    h = np.maximum(0.,z@p[0]+p[1])
    return h@p[2]+z@p[3],h


def grad(z,y,keep,p):
    b,k = keep.shape
    logits,h = forward(z,p)
    logits = np.where(keep,logits.reshape(b,k),-np.inf)
    r = np.exp(logits-logits.max(1,keepdims=True))
    r /= r.sum(1,keepdims=True)
    r[np.arange(b),y] -= 1
    r = r.ravel()/b
    dh = (r[:,None]*p[2])*(h>0)
    return [z.T@dh,dh.sum(0),h.T@r,z.T@r]


def padded(rows):
    k = max(len(x) for x,_ in rows)
    panel = np.zeros((len(rows),k,D))
    keep = np.zeros((len(rows),k),bool)
    y = np.zeros(len(rows),int)
    for j,(x,i) in enumerate(rows):
        panel[j,:len(x)] = x
        keep[j,:len(x)] = True
        y[j] = i
    return panel,y,keep


def bp(rows,seed):
    p = init(seed)
    m,v = ([np.zeros_like(a) for a in p] for _ in (0,1))
    order = np.random.default_rng(seed+1000)
    panel,y,keep = padded(rows)
    t = 0
    for _ in range(24):
        ix = order.permutation(len(panel))
        for start in range(0,len(ix),64):
            subset = ix[start:start+64]
            g = grad(panel[subset].reshape(-1,D),y[subset],keep[subset],p)
            t += 1
            for j,e in enumerate(g):
                m[j] = .9*m[j]+.1*e
                v[j] = .999*v[j]+.001*e**2
                p[j] -= .003*(m[j]/(1-.9**t))/(np.sqrt(v[j]/(1-.999**t))+1e-8)
    need(all(np.isfinite(w).all() for w in p),"fit")
    return p


def parameters(buckets,n):
    parts = [list(chain.from_iterable(group[:n])) for group in buckets]
    rows = list(chain.from_iterable(parts))
    cost = {}
    a = cpu()
    tables = [table(z) for z in parts]
    w = ridge(sum(tables))
    cost["pair"] = cpu()-a
    need(np.array_equal(sum(tables),table(rows)),"merged")
    masks = subsets(tables)
    need(np.array_equal(masks[15],w),"all")
    a = cpu()
    single = ridge(table(rows,False))
    cost["point"] = cpu()-a
    models = dict(pair=w,point=single)
    for seed in SEEDS:
        a = cpu()
        m = bp(rows,seed)
        label = "bp"+str(seed)
        models[label] = m
        cost[label] = cpu()-a
    record = dict(shots=n,steps=list(map(len,parts)),candidates=[sum(len(x) for x,_ in group) for group in parts],
                  source=[key(m) for m in tables],pair=[key(v) for v in masks.values()],point=key(single),
                  bp={k:[key(z.astype("<f8")) for z in v] for k,v in models.items() if k.startswith("bp")})
    return models,masks,record,cost


def action(x,w):
    if isinstance(w,list):
        s,_ = forward(x.astype(float),w)
        ticks = np.rint(s*Q).astype("<i8")
    else:
        ticks = x.astype("<i8")@w
    return int(ticks.argmax())


def policies(models,masks,include_masks=False):
    members = [models["bp"+str(s)] for s in SEEDS]
    def vote(x):
        return int(np.bincount([action(x,w) for w in members],minlength=len(x)).argmax())
    result = {k:(lambda x,w=m:action(x,w)) for k,m in models.items()}
    result["vote"] = vote
    if include_masks:
        for j in range(15):
            result[f"part{j}"] = lambda x,w=masks[j]:action(x,w)
    return result
