"""Training-only center selection and bounded co-occurrence groups."""
from collections import defaultdict
from hashlib import sha256

import numpy as np

from talk_data import need

EDGE = np.dtype([("i","<u2"),("j","<u2"),("s","<f8")])
SEEDS = (41,83,127)
WIDTHS = (0,32,128,256,512)


def entries(u,v,values):
    need(len(u)==len(v)==len(values))
    need(np.all((u>=0)&(u<65536)&(v>=0)&(v<65536)))
    out = np.empty(len(u),dtype=EDGE)
    out["i"],out["j"],out["s"] = u,v,values
    return out.tobytes()


def decode(buf,n,m):
    q = np.frombuffer(buf,dtype=EDGE)
    need(np.all((q["i"]<n)&(q["j"]<m)&np.isfinite(q["s"])&(q["s"]!=0)))
    return q["i"].astype(np.int64),q["j"].astype(np.int64),q["s"]


def presence(x):
    v = x.copy().tocsr()
    v.sum_duplicates()
    v.eliminate_zeros()
    v.data.fill(1.)
    return v


def counts(x):
    q = presence(x).getnnz(axis=0)
    need(np.all(q<65536))
    return q.astype("<u2").tobytes()


def propose(x,allowed,k=4):
    z = presence(x)
    total = z.getnnz(axis=0).astype(float)
    edge = (z.T@z).tocoo()
    i,j = edge.row,edge.col
    use = allowed[i]&allowed[j]&(i!=j)
    i,j = i[use],j[use]
    val = edge.data[use]/np.sqrt(total[i]*total[j])
    order = np.lexsort((j,-val,i))
    ix = np.arange(len(i))
    changes = np.diff(i[order],prepend=-1)!=0
    choice = order[ix-np.maximum.accumulate(np.where(changes,ix,0))<k]
    return entries(i[choice],j[choice],val[choice])


def communities(allowed,proposals,capacity):
    ids = np.flatnonzero(allowed).tolist()
    edges = defaultdict(float)
    for buf in proposals:
        u,v,s = decode(buf,len(allowed),len(allowed))
        need(np.all(allowed[u]&allowed[v]&(u!=v)&(s>0)&(s<=1)))
        for i,j,value in zip(u.tolist(),v.tolist(),s.tolist()):
            edges[min(i,j),max(i,j)] += value
    owner = {i:i for i in ids}
    nodes = {i:[i] for i in ids}
    for (i,j),value in sorted(edges.items(),key=lambda z:(-z[1],z[0])):
        a,b = owner[i],owner[j]
        if a==b or len(nodes[a])+len(nodes[b])>capacity:
            continue
        if (len(nodes[a]),-a)<(len(nodes[b]),-b):
            a,b = b,a
        for r in nodes.pop(b):
            owner[r] = a
            nodes[a].append(r)
    groups = []
    for block in sorted(nodes.values(),key=lambda x:(-len(x),min(x))):
        for g in groups:
            if len(g)+len(block)<=capacity:
                g.extend(block)
                break
        else:
            groups.append(block.copy())
    return [np.array(sorted(g)) for g in groups]


def layout(xs,h,selector="high",method="ordered",seed=41,capacity=128):
    """xs contains the lexical columns only. Neither labels nor evaluation data are inputs."""
    n = xs[0].shape[1]
    need(0<=h<=n<65536 and capacity>0 and all(x.shape[1]==n for x in xs))
    idx = np.arange(n)
    price = dict(freq=0,notice=0,proposals=0,map=0)
    if not h:
        hub = idx[:0]
    elif selector=="random":
        hub = np.random.default_rng(seed).permutation(n)[:h]
    else:
        need(selector in ("high","low"))
        reports = [counts(x) for x in xs]
        price["freq"] = sum(map(len,reports))
        total = np.sum([np.frombuffer(b,dtype="<u2") for b in reports],axis=0,dtype=np.int64)
        hub = np.lexsort((idx,-total if selector=="high" else total))[:h]
    allowed = np.ones(n,bool)
    allowed[hub] = False
    other = idx[allowed]
    if method=="graph":
        price["notice"] = len(xs)*len(hub.astype("<u2").tobytes())
        proposals = [propose(x,allowed) for x in xs]
        price["proposals"] = sum(map(len,proposals))
        groups = communities(allowed,proposals,capacity)
    else:
        need(method in ("ordered","shuffle"))
        if method=="shuffle":
            other = np.random.default_rng(seed).permutation(other)
        groups = [other[i:i+capacity] for i in range(0,len(other),capacity)]
    group = np.zeros(n,dtype="<u2")
    for j,ix in enumerate(groups):
        group[ix] = j+1
    need(np.array_equal(allowed,group>0))
    need(sum(len(g) for g in groups)+len(hub)==n)
    price["map"] = len(xs)*len(group.tobytes())
    return group,price


def manifest(group):
    return dict(topology=sha256(group.astype("<u2").tobytes()).hexdigest(),
                lengths=np.bincount(group)[1:].tolist())
