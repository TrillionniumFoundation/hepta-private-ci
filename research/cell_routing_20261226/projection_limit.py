"""Empirical deterministic prediction ceilings. These touch labels, never train a model."""
from collections import Counter, defaultdict

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_array

from prefix import require


def partition(x):
    require(x.dtype==np.uint8 and np.all(x<=1),"binary patterns")
    _, ids = np.unique(np.packbits(x,axis=1),axis=0,return_inverse=True)
    return ids.reshape(-1)


def conflicts(keys,y,spans):
    """Drop infeasible vertices, then join trials with conflicting label requirements."""
    by_key = defaultdict(lambda:defaultdict(set))
    impossible = 0
    n = 0
    for sl in spans:
        labels = {}
        valid = True
        for k,t in zip(keys[sl],y[sl],strict=True):
            if labels.setdefault(k,t)!=t:
                valid = False
                break
        if valid:
            for k,t in labels.items():
                by_key[k][t].add(n)
            n += 1
        else:
            impossible += 1
    edges = set()
    for groups in by_key.values():
        previous = set()
        for vertices in groups.values():
            edges.update((min(i,j),max(i,j)) for i in previous for j in vertices)
            previous.update(vertices)
    return impossible, n, sorted(edges)


def maximum(n,edges):
    if not edges:
        return n
    # At most one endpoint per conflicting pair. Binary variables are trial indicators.
    row = np.repeat(np.arange(len(edges)),2)
    ij = np.asarray(edges,dtype=np.int32).ravel()
    a = coo_array((np.ones(len(row)),(row,ij)),shape=(len(edges),n)).tocsc()
    r = milp(-np.ones(n),integrality=np.ones(n),bounds=Bounds(0,1),
             constraints=LinearConstraint(a,ub=1),options={"mip_rel_gap":0,"time_limit":30})
    require(r.success and r.mip_gap<=1e-9,"unresolved upper bound")
    z = np.rint(r.x).astype(int)
    require(set(z)<={0,1} and all(z[i]+z[j]<=1 for i,j in edges)
            and abs(z.sum()+r.mip_dual_bound)<1e-6 and abs(z.sum()+r.fun)<1e-6,
            "solver disagreement")
    return int(z.sum())


def ceiling(ids,y,spans,who=None):
    keys = list(ids if who is None else zip(who,ids,strict=True))
    counts = defaultdict(Counter)
    for k,t in zip(keys,y,strict=True):
        counts[k][t] += 1
    miss = sum(sum(v.values())-max(v.values()) for v in counts.values())
    impossible,n,edges = conflicts(keys,y,spans)
    return dict(rows=len(y),patterns=len(counts),ambiguous=sum(len(v)>1 for v in counts.values()),
                minimum_misses=miss,trials=len(spans),internally_inconsistent=impossible,
                conflicting_pairs=len(edges),maximum_full=maximum(n,edges))
