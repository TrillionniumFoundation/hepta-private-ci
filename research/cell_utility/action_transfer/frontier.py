"""Exhaust deterministic thresholds with history-dependent emissions and repeated ties."""
import numpy as np
from .archive import need
from .stack import advance,design
from .nested import compare


def propagate(sizes,y,k,decision):
    n = len(sizes)
    ids = np.arange(n)
    pos = sizes.cumsum()-sizes
    low = np.full(n,-np.inf)
    high = np.full(n,np.inf)
    prev = np.full(n,k,np.int32)
    last = prev.copy()
    gap = np.full(n,3,np.int32)
    tally = np.zeros((n,3),np.int64)
    end = []
    visits = peak = 0
    for j in range(max(sizes)):
        ix = pos[ids]+j
        choice,margin = decision(ix,prev,last,gap)
        need(np.isfinite(margin).all() and ((0<choice)&(choice<k)).all(),"decision")
        visits += len(ix)
        a = np.flatnonzero(low<margin)
        b = np.flatnonzero(margin<high)
        sel = np.r_[a,b]
        out = np.r_[choice[a],np.zeros(len(b),np.int32)]
        low = np.r_[low[a],np.maximum(low[b],margin[b])]
        high = np.r_[np.minimum(high[a],margin[a]),high[b]]
        need(np.all(low<high),"nonempty")
        last,gap = advance(last[sel],gap[sel],out)
        prev = out
        ids = ids[sel]
        truth = y[ix[sel]]
        right = out==truth
        tally = tally[sel]+np.column_stack((right&(truth!=0),(out!=0)&(truth==0),right))
        done = sizes[ids]==j+1
        peak = max(peak,len(ids))
        end.append((ids[done],low[done],high[done],tally[done]))
        ids,low,high,prev,last,gap,tally = (v[~done] for v in (ids,low,high,prev,last,gap,tally))
    need(not len(ids),"terminal")
    ids,low,high,tally = (np.concatenate(parts) for parts in zip(*end,strict=True))
    order = np.lexsort((low,ids))
    s = ids[order]
    changed = s[1:]!=s[:-1]
    need(np.array_equal(np.unique(ids),np.arange(n)) and
         np.all(low[order][np.r_[True,changed]]==-np.inf) and
         np.all(high[order][np.r_[changed,True]]==np.inf) and
         np.array_equal(low[order][1:][~changed],high[order][:-1][~changed]),"exact partition")
    total = np.column_stack((tally[:,-1]==sizes[ids],tally))
    x = np.unique(low)
    delta = np.zeros((len(x)+1,4),np.int64)
    np.add.at(delta,np.searchsorted(x,low),total)
    np.add.at(delta,np.searchsorted(x,high),-total)
    curve = delta.cumsum(axis=0)
    need(not curve[-1].any() and np.all(curve>=0),"event balance")
    return x,curve[:-1],dict(intervals=len(x),visits=visits,peak=peak,paths=len(ids),
                              max_per_episode=int(np.bincount(ids).max()))


def trace(d,w,r):
    def decision(ix,prev,last,gap):
        parts = tuple(a[ix] for a in d["signal"])
        z = d.get('transform',design)(w,parts,d["pos"][ix],prev,last,gap,"main")
        return compare(z,r)
    return propagate(d["sizes"],d["y"],r.shape[1],decision)


def region(values):
    a,b,c,d = values.T
    both = (a>199)&(b>=1389)
    calls = (c<=426)&(b>=1389)
    labels = np.arange(len(a))
    def pick(ok,key):
        ids = labels[ok]
        return int(ids[key[ok].argmax()]) if len(ids) else None
    return dict(top=pick(a==max(a),-c),min_false=pick(both,-c),max_complete=pick(calls,a),
                first_pass=pick(calls&(a>199),a),passes=int(sum(calls&(a>199))))
