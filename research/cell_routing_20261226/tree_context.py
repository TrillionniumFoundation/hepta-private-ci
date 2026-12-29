"""BOS-aware interpolated continuation models. No target from evaluation reaches fit()."""
from dataclasses import dataclass
import numpy as np
from suffix_inputs import check
from suffix_train import RADIX,EOS

BOS = 30
MAX = 11
MASK11 = (1 << (MAX*5))-1
MODELS = ("K6plain","K6raw","K6","K11","L11")
ARMS = ("joint8S","D")+MODELS+("KD","LD")


def events(lines):
    n = sum(len(s)+1 for s in lines)
    h = np.empty(n,dtype=np.int64)
    y = np.empty(n,dtype=np.int64)
    lengths = np.empty(n,dtype=np.int64)
    t = 0
    for x in lines:
        check(x and max(x)<EOS,"alphabet")
        a = BOS
        for j,b in enumerate(x+bytes([EOS])):
            h[t],y[t],lengths[t] = a,b,j+1
            a = ((a<<5)|b)&MASK11
            t += 1
    return h,y,lengths


def counts(lines,old=None):
    # Process high orders first. Each distinct longer arrow has one immediate
    # shorter suffix. At a BOS node there is no left neighbour, so keep raw.
    h,y,n = events(lines)
    result = []
    extension = None
    used = 0
    for d in range(MAX,-1,-1):
        mark = 1<<(5*d)
        take = n>=d
        code = ((mark|(h[take]&(mark-1)))<<5)|y[take]
        ids,raw = np.unique(code,return_counts=True)
        if len(ids)==0:
            continue
        names = ids>>5
        initial = (((names>>(5*(d-1)))&31)==BOS) if d else np.zeros(len(ids),dtype=bool)
        if old is not None and d<=6:
            for a,b in zip(ids[~initial].tolist(),raw[~initial].tolist(),strict=True):
                check(old.get(a)==b,"prior six-order count")
                used += 1
        if extension is None:
            check(initial.all() or d==MAX,"depth")
            k = raw
        else:
            short = (mark<<5)|(extension&((mark<<5)-1))
            slot = ids.searchsorted(short)
            check((slot<len(ids)).all() and np.array_equal(ids[slot],short),"suffix link")
            k = np.bincount(slot,minlength=len(ids))
            check(np.array_equal(k==0,initial),"boundary split")
            k[initial] = raw[initial]
        keys,index = np.unique(names,return_inverse=True)
        result.append((d,keys,index,ids&31,raw,k))
        extension = ids
    if old is not None:
        check(used==len(old),"all original arrows")
    return result[::-1]


@dataclass
class Band:
    keys: np.ndarray
    # columns 0 and 1 are K11 and L11, then K6, then raw
    dist: np.ndarray
    plain: int


def fit(lines,old=None):
    table = []
    for d,keys,index,y,raw,k in counts(lines,old):
        check(d==len(table),"depth sequence")
        prev = table[-1] if d else None
        pos = None
        boundary = 0
        if d:
            mark = 1<<(5*(d-1))
            want = mark|(keys&(mark-1))
            pos = prev.keys.searchsorted(want)
            check(np.array_equal(prev.keys[pos],want),"parent")
            boundary = np.count_nonzero(((keys>>(5*(d-1)))&31)==BOS)
        p = np.empty((len(keys),4 if d<=6 else 2,RADIX))
        for j,discount in enumerate((.75,.5,.75,.75)[:p.shape[1]]):
            values = raw if j==3 or (j==2 and d==6) else k
            N = np.bincount(index,weights=values)
            D = np.bincount(index)
            p[:,j] = 0.
            p[index,j,y] = values-discount
            parent = 1./RADIX if d==0 else prev.dist[pos,j]
            p[:,j] += (discount*D[:,None])*parent
            p[:,j] /= N[:,None]
            check(p[:,j].min()>0 and abs(p[:,j].sum(axis=1)-1).max()<1.e-12,"law")
        table.append(Band(keys,p,len(keys)-int(boundary)))
    return table


def lookup(table,h,j):
    res = np.empty((len(h),len(MODELS),RADIX))
    # A history shorter than the cap includes the unique BOS. If unseen,
    # remove it and the same raw law implements the plain model.
    remaining = np.ones((len(h),3),dtype=bool)
    for d in range(min(j+1,len(table)-1),-1,-1):
        active = np.flatnonzero(remaining.any(axis=1))
        if not len(active):
            break
        s = table[d]
        mark = 1<<(5*d)
        key = mark|(h[active]&(mark-1))
        slot = np.minimum(s.keys.searchsorted(key),len(s.keys)-1)
        hit = s.keys[slot]==key
        a,b = active[hit],slot[hit]
        if len(a)==0:
            continue
        long = remaining[a,0]
        res[a[long],3:5] = s.dist[b[long],:2]
        remaining[a,0] = False
        if d<=6:
            short = remaining[a,1]
            res[a[short],1] = s.dist[b[short],3]
            res[a[short],2] = s.dist[b[short],2]
            remaining[a,1] = False
            if d<=j:
                plain = remaining[a,2]
                res[a[plain],0] = s.dist[b[plain],3]
                remaining[a,2] = False
    check(not remaining.any(),"missing history")
    return res
