"""Peer-selected onset with independent local confirmation. Fixed simulated inputs only."""
from fractions import Fraction as F
from functools import lru_cache
import numpy as np

import drift as d
from calibrate import check

CELLS = 16
FOLDS = 8
REPS = 64
WRONG = F(21,25)
H = d.T
GOOD,BAD = d.constants()[0][1]
TARGET = d.factor(F(2560))+1
HALF = d.factor(F(5120))+1
CONFIRM = d.factor(F(40))+1
CASES = ("clean","global","group","one","mixed","late")


def affinity(n,y):
    """Rank centered correlations by signed squared value. Ties by peer number."""
    check(n.shape==y.shape==(48,16) and n.dtype==y.dtype==np.int64 and
          np.all((0<=y)&(y<=n)&(n<=1024)),"history")
    # Compute scalar products with Python integers, including centering.
    r = (4096*y-3624*n).T.tolist()
    means = [sum(s) for s in r]
    def gram(i,j):
        return 48*sum(x*y for x,y in zip(r[i],r[j]))-means[i]*means[j]
    diag = [gram(i,i) for i in range(CELLS)]
    check(min(diag)>0,"no variability")
    def rank(i,j):
        x = gram(i,j)
        return -F(x*abs(x),diag[i]*diag[j]),j
    return [sorted((j for j in range(CELLS) if j!=i),key=lambda j:rank(i,j))[:3]
            for i in range(CELLS)]


def chooser(seed):
    return np.random.Generator(np.random.PCG64(seed))


@lru_cache(None)
def public():
    read,mass,gain,slope = d.pricing()
    return float(mass),float(gain+slope*(d.P-d.B)),float(gain+slope*(WRONG-d.B))


def topology(fold):
    rng = chooser(20261226300+fold)
    groups = rng.permutation(np.repeat(np.arange(4),4))
    order = np.arange(CELLS)
    random = [rng.choice(order[order!=i],size=3,replace=False).tolist() for i in order]
    perfect = [order[(groups==groups[i])&(order!=i)].tolist() for i in order]
    full = [order[order!=i].tolist() for i in order]
    views = {"random":random,"oracle":perfect,"dense":full}
    outages = rng.random((48,4))<.25
    for strong,rate in enumerate((.84,.60)):
        rg = chooser(20261226320+2*fold+strong)
        n = rg.binomial(1024,public()[0],size=(48,CELLS))
        y = rg.binomial(n,np.where(outages[:,groups],rate,float(d.P)))
        views[("weak","strong")[strong]] = affinity(n,y)
    return groups,views


def deployment(fold,groups,case):
    check(case in CASES and groups.shape==(CELLS,),"phase")
    bad = np.zeros(CELLS,dtype=bool)
    period = 128 if case=="clean" else 112 if case=="late" else 64
    if case=="global":
        bad[:] = True
    elif case in ("group","late"):
        bad = groups==0
    elif case in ("one","mixed"):
        for j in range(1 if case=="one" else 4):
            bad[np.flatnonzero(groups==j)[0]] = True
    seed = 20261226400+6*fold+CASES.index(case)
    rng = chooser(seed)
    n = rng.binomial(d.SIZE,public()[0],size=(REPS,CELLS,H))
    rates = np.where(bad[:,None]&(np.arange(H)>=period),float(WRONG),float(d.P))
    x = rng.binomial(n,rates)
    return n,x,bad,period


def increments(n,x):
    check(n.shape==x.shape and n.dtype==x.dtype==np.int64 and n.shape[-2:]==(CELLS,H) and
          np.all((0<=x)&(x<=n)&(n<=d.SIZE)),"counts")
    check(2*max(abs(GOOD),abs(BAD))*d.SIZE*CELLS*H < 1<<63,"integer range")
    return x*GOOD+(n-x)*BAD


def cumulative(z):
    zero = np.zeros(z.shape[:-1]+(1,),dtype=np.int64)
    p = np.concatenate((zero,z.cumsum(axis=-1)),axis=-1)
    past = np.minimum.accumulate(p[...,:-1],axis=-1)
    return p,p[...,1:]-past,past


def first(test):
    return np.where(test.any(axis=-1),test.argmax(axis=-1)+1,H+1)


def peer_sum(rows,graph):
    check(len(graph)==CELLS,"width")
    for i,r in enumerate(graph):
        check(len(r)==len(set(r)) and 0<len(r)<CELLS and i not in r and
              all(type(j)==int and 0<=j<CELLS for j in r),"peers")
    return np.stack([rows[:,g].sum(axis=1) for g in graph],axis=1)


def onset(peer):
    pre,scores,minimum = cumulative(peer)
    cue = first(scores>=TARGET)
    pos = np.minimum(cue,H)-1
    target = np.take_along_axis(minimum,pos[...,None],axis=-1)
    # Earliest matching prefix occurs before the chosen cue.
    start = (pre[...,:-1]==target).argmax(axis=-1)
    check(np.all(start<cue),"causality")
    return cue,start


def monitor(local,peer):
    cue,start = onset(peer)
    own,values,_ = cumulative(local)
    ref = np.take_along_axis(own,start[...,None],axis=-1)
    post = (np.arange(1,H+1)>=cue[...,None])&(own[...,1:]-ref>=CONFIRM)
    verified = first((values>=HALF)|post)
    pooled = first(cumulative(local+peer)[1]>=TARGET)
    return pooled,verified


def outcome(t,bad,period):
    check(t.shape[-1]==CELLS and 0<period<=H and np.all((1<=t)&(t<=H+1)),"times")
    active = np.minimum(t,H)
    healthy = ~bad
    post = np.maximum(0,active-period)*bad
    return [int(active.sum()-post.sum()),int(post.sum()),int((t[:,healthy]<H).sum()),
            int((t[:,bad]>H).sum()),int((t[:,bad]<=period).sum())]


def rate(row,count,scale=1):
    _,a,b = public()
    clean,post,off,miss,early = row
    size = REPS*scale
    return dict(gain=(a*clean+b*post)/(size*CELLS*H),
                extra=post*d.SIZE/(size*count) if count else None,
                collateral=off/(size*(CELLS-count)) if count<CELLS else None,
                miss=miss/(size*count) if count else None,early=early/(size*count) if count else None)
