"""Feasibility of shared candidate rankings. Strict arcs point from earlier rivals to the true choice."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from argument_model import all_true
from method_data import NONE
from prefix import require


@dataclass
class Units:
    count: int
    routed: int
    possible: int
    typed: int
    independent: dict
    nfeatures: int


def local_conflict(edges):
    """Small graph test. Does a strict edge have a return path?"""
    edges = tuple(edges)
    adj = defaultdict(list)
    for i,j,k in edges:
        adj[i].append(j)
    for i,j,k in edges:
        if k and j in adj:
            queue = [j]
            seen = {j}
            for u in queue:
                if u==i:
                    return True
                for v in adj.get(u,()):
                    if v not in seen:
                        queue.append(v)
                        seen.add(v)
    return False


def make(d,route,episode):
    _,code = np.unique(np.packbits(d.x,axis=1,bitorder="little").view("<u8").ravel(),return_inverse=True)
    code = code.tolist()
    true = d.chosen==d.truth[d.call]
    require(np.array_equal(d.call[true],np.flatnonzero(d.truth!=NONE)),"reference")
    reference = np.flatnonzero(true)
    covered = all_true(d.target>=0,d.field_end)&(d.extra==0)
    if episode:
        m = int(d.group.max())+1
        ix = d.group[d.call]
        hits = np.bincount(d.group[route!=d.truth],minlength=m)==0
    else:
        m = len(reference)
        ix = np.zeros(len(true),np.int32)
        ix[true] = np.arange(m)
        hits = route[d.call[true]]==d.chosen[true]
    feasible = hits & (np.bincount(ix[true&~covered],minlength=m)==0)
    items = {int(q):set() for q in np.flatnonzero(feasible)}
    for j in reference:
        key = int(ix[j])
        if feasible[key]:
            for f in range(d.field_end[j],d.field_end[j+1]):
                lo,hi,y = int(d.bound[f]),int(d.bound[f+1]),int(d.target[f])
                require(lo<=y<hi,"candidate index")
                for r in range(lo,hi):
                    if code[r]!=code[y] or r<y:
                        items[key].add((code[r],code[y],int(r<y)))
    clean = {k:tuple(sorted(u)) for k,u in items.items() if not any(i==j for i,j,s in u)}
    kept = {k:u for k,u in clean.items() if not local_conflict(u)}
    return Units(m,int(hits.sum()),int(feasible.sum()),len(clean),kept,max(code)+1)


def active(items,n):
    u = [(i,j,k,s) for s in items for i,j,k in items[s]]
    if not u:
        return {}
    i,j,t,k = np.array(u,np.int64).T
    g = coo_matrix((np.ones(len(u),np.int32),(i,j)),shape=(n,n)).tocsr()
    _,comp = connected_components(g,connection="strong")
    loop = comp[i]==comp[j]
    ids = set(comp[i[loop&(t!=0)]].tolist())
    return {s:tuple((i,j,k) for i,j,k in edges if comp[i]==comp[j] and comp[i] in ids)
            for s,edges in items.items() if any(comp[i]==comp[j] and comp[i] in ids for i,j,k in edges)}


def pairs(reduced):
    sources = defaultdict(list)
    for a,edges in reduced.items():
        for i,j,t in edges:
            sources[i,j].append((a,t))
    found = set()
    for (i,j),left in sources.items():
        if i<j:
            for a,t in left:
                for b,u in sources.get((j,i),()):
                    if t or u:
                        require(a!=b,"local conflict")
                        found.add((min(a,b),max(a,b)))
    return found

