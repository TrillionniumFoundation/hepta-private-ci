"""Exact signed utility attribution. Every public estimate concerns a fixed finite replay."""
from functools import lru_cache
from itertools import permutations
from math import comb

import numpy as np

from ..model import check


COUNT = 8
FULL = 255
COPY = 256
COLLAPSE = np.array([(v&FULL)|int(bool(v&COPY)) for v in range(512)])
REPLICATE = np.array([v if not v&COPY or v&1 else (v&FULL)|1 for v in range(512)])
TOL = 1e-10


@lru_cache(maxsize=512)
def weights(mask):
    check(0<=mask<512,"mask")
    m = int(mask).bit_count()
    out = np.zeros((9,512))
    for j in range(9):
        bit = 1<<j
        if not mask&bit:
            continue
        rest = mask^bit
        subset = rest
        while True:
            k = subset.bit_count()
            weight = 1./(m*comb(m-1,k))
            out[j,subset] -= weight
            out[j,subset|bit] += weight
            if not subset:
                break
            subset = (subset-1)&rest
    return out


def shapley(values,mask):
    matrix = weights(mask)
    relevant = np.flatnonzero(np.any(matrix!=0.,axis=0))
    check(np.isfinite(values[relevant]).all() and values[0]==0.,"missing game")
    out = matrix@np.nan_to_num(values)
    check(abs(out.sum()-values[mask])<TOL,"efficiency")
    return out


def deletion(values,mask):
    return np.array([values[mask]-values[mask^(1<<i)] if mask&(1<<i) else 0.
                     for i in range(8)])


def chronological(values,target):
    return np.array([values[(1<<(i+1))-1]-values[(1<<i)-1] if i<target else 0.
                     for i in range(8)])


def credit(values,mask):
    v = shapley(values,mask)
    return dict(utility=float(values[mask]),shapley=v[:8].tolist(),
                deletion=deletion(values,mask).tolist(),efficiency=abs(float(v.sum()-values[mask])))


def duplicates(values,mask):
    check(1<=mask<=FULL and mask&1,"source zero required")
    merged = values[COLLAPSE]
    original = shapley(values,mask)
    raw = shapley(values,mask|COPY)
    dedup = shapley(merged,mask|COPY)
    # Identify source 0 and its alias before voting. Compare every coalition
    # using the alias as the selected representative of this equivalence class.
    representatives = np.arange(512)
    representatives[:256] += (representatives[:256]&1)*(COPY-1)
    grouped = merged[representatives]
    relevant = np.array([j for j in range(256) if j&~mask==0])
    check(np.array_equal(grouped[relevant],values[relevant]),"merged coalition")
    canonical = shapley(grouped,mask)
    check(np.allclose(original,canonical,rtol=0.,atol=TOL),"merged credit")
    check(abs(raw[0]-raw[8])<TOL and abs(dedup[0]-dedup[8])<TOL,"replica symmetry")
    return np.stack((original,raw,dedup,canonical))


def replica_summary(rows):
    out = {}
    for name,v in zip(("original","naive","row_dedup","identity_merge"),rows,strict=True):
        out[name] = dict(utility=float(v.sum()),combined=float(v[0]+v[8]),shares=v.tolist(),
                         max_other_shift=float(np.max(np.abs(v[1:8]-rows[0,1:8]))))
    return out


def describe(items):
    return dict(minimum=float(items.min()),maximum=float(items.max()),mean=float(items.mean()),
                negative=int(np.count_nonzero(items<-TOL)),neutral=int(np.count_nonzero(abs(items)<=TOL)),
                positive=int(np.count_nonzero(items>TOL)))


def every_order(games,sizes):
    table = np.zeros((8,256,8))
    for t in range(8):
        for mask in range(256):
            if not mask&(1<<t):
                table[t,mask] = shapley(games[t],mask)[:8]
    orders = np.array(list(permutations(range(8))))
    steps = 1<<orders
    visible = np.cumsum(steps,axis=1)-steps
    check(not np.any(visible&steps),"target leakage")
    raw = table[orders,visible]
    active = (visible[:,:,None]&(1<<np.arange(8)))!=0
    check(np.all(raw[~active]==0.),"future credit")
    weight = sizes[orders].astype(float)
    weight[:,0] = 0.
    weight /= weight.sum(axis=1,keepdims=True)
    values = np.sum(raw*weight[:,:,None],axis=1)
    utility = np.sum(games[orders,visible]*weight,axis=1)
    error = float(np.max(np.abs(values.sum(axis=1)-utility)))
    last = values[np.arange(len(values)),orders[:,-1]]
    check(error<TOL and not np.any(last),"last source")
    return dict(count=len(orders),efficiency=error,utility=describe(utility),
                last_nonzero=int(np.count_nonzero(last)),original=values[0].tolist(),
                reverse=values[-1].tolist(),reverse_utility=float(utility[-1]),
                credits=[describe(v) for v in values.T])


def online(games,sizes):
    parts,replicas = [],[]
    for t in range(8):
        mask = (1<<t)-1
        row = credit(games[t],mask)
        row["ordered"] = chronological(games[t],t).tolist()
        row["dialogues"] = int(sizes[t])
        row["oracle"] = float(games[t,FULL^(1<<t)])
        check(abs(sum(row["ordered"])-row["utility"])<TOL and
              all(not any(row[k][t:]) for k in ("shapley","ordered","deletion")),"causality")
        parts.append(row)
        if t:
            replicas.append(duplicates(games[t],mask))
    weights = sizes[1:]/sizes[1:].sum()
    def average(k):
        return (weights@np.asarray([row[k] for row in parts[1:]])).tolist()
    aggregate = {k:average(k) for k in ("utility","shapley","ordered","deletion","oracle")}
    replica = replica_summary(np.einsum("j,jkl->kl",weights,np.stack(replicas)))
    all_orders = every_order(games,sizes)
    check(np.allclose(all_orders["original"],aggregate["shapley"],atol=TOL,rtol=0.),"order")
    return dict(targets=parts,aggregate=aggregate,replica=replica,orders=all_orders)
