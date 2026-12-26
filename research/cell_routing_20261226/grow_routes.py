"""Fit table supports, transfer local transitions and compile witnessed two-input maps."""
from itertools import combinations

import numpy as np

from prefix import require

SUBSETS = {d:np.array(list(combinations(range(8),d))) for d in (1,2,3)}


def index(x,ids):
    y = np.zeros(len(x),int)
    for k in ids:
        y = 4*y+x[:,k]
    return y


def tables(x,y,coords):
    n,k = coords.shape
    inputs = np.zeros((len(x),n),int)
    for j in range(k):
        inputs = 4*inputs+x[:,coords[:,j]]
    size = 4**k
    cells = (np.arange(n)*size+inputs)*4+y[:,None]
    return np.bincount(cells.ravel(),minlength=n*size*4).reshape(n,size,4)


def select(x,y):
    candidates = []
    for k,coords in SUBSETS.items():
        h = tables(x,y,coords)
        scores = h.max(axis=2).sum(axis=1)
        b = int(scores.argmax())
        grid = np.where(h[b].sum(axis=1)>0,h[b].argmax(axis=1),-1)
        candidates.append((int(scores[b]),coords[b],grid))
    for score,ids,t in candidates:
        if score==len(x):
            return candidates[1],(score,ids,t)
    raise ValueError("no consistent support")


def infer_missing(raw,k):
    """Change one feature at a time, using only a previously identified response map."""
    data = raw.copy().reshape((4,)*k)
    while True:
        before = data.copy()
        extra = {}
        for axis in range(k):
            # A fiber holds fixed all the other coordinates in the selected support.
            fibers = np.moveaxis(before,axis,-1).reshape(-1,4)
            rel = {}
            for row in fibers:
                seen = np.flatnonzero(row>=0)
                for a in seen:
                    for b in seen:
                        key = (a,b,row[a])
                        if rel.setdefault(key,row[b]) != row[b]:
                            return None
            for cell in zip(*np.where(before==-1),strict=True):
                address = list(cell)
                b = address[axis]
                for a in range(4):
                    address[axis] = a
                    key = a,b,before[tuple(address)]
                    if key in rel and extra.setdefault(cell,rel[key])!=rel[key]:
                        return None
        if not extra:
            return data if (data>=0).all() else None
        for cell,target in extra.items():
            data[cell] = target


def compose(ids,raw):
    table = infer_missing(raw,len(ids))
    if table is None:
        return None
    # Position 0 is the lowest selected channel. Derive the remaining update functions.
    k = len(ids)
    start = table[(slice(None),)+(0,)*(k-1)]
    if len(np.unique(start))!=4:
        return None
    moves = np.zeros((k-1,4,4),int)
    for j in range(1,k):
        for v in range(4):
            key = [0]*k
            key[0],key[j] = slice(None),v
            moves[j-1,v,start] = table[tuple(key)]
    # Check *all* cells against the composition, including observed points.
    check = np.indices((4,)*k).reshape(k,-1).T
    state = start[check[:,0]]
    for j,t in enumerate(moves):
        state = t[check[:,j+1],state]
    if not np.array_equal(state,table.ravel()):
        return None
    return start,moves


def lookup(x,ids,labels):
    return np.maximum(0,labels[index(x,ids)])


def route(x,ids,base,moves):
    state = base[x[:,ids[0]]]
    for j,t in enumerate(moves):
        state = t[x[:,ids[j+1]],state]
    return state


def joint(x,z):
    # Inner product of concatenated categorical indicators for all size 1..3 subsets.
    c = (x[:,None,:]==z[None,:,:]).sum(axis=2)
    return (c+c*(c-1)//2+c*(c-1)*(c-2)//6).astype(float)


def features(x):
    return np.column_stack((np.eye(4)[x].reshape(len(x),32),np.ones(len(x))))


def bp(x,y,g):
    a = features(x)
    truth = np.eye(4)[y]
    u = g.normal(0,0.15,(33,64))
    v = g.normal(0,0.15,(64,4))
    tracking = [(np.zeros_like(p),np.zeros_like(p)) for p in (u,v)]
    for i in range(1,129):
        h = np.maximum(0,a@u)
        logits = h@v
        p = np.exp(logits-logits.max(axis=1,keepdims=True))
        err = (p/p.sum(axis=1,keepdims=True)-truth)/len(a)
        grads = a.T@((err@v.T)*(h>0)), h.T@err
        for w,grad,(m,s) in zip((u,v),grads,tracking,strict=True):
            m *= .9
            m += .1*grad
            s *= .999
            s += .001*grad*grad
            w -= .02*(m/(1-.9**i))/(np.sqrt(s/(1-.999**i))+1e-8)
    return u,v


def fit_tables(x,y):
    pair,(mass,ids,tab) = select(x,y)
    require(mass==len(y),"labels")
    graph = compose(ids,tab)
    p = {"pair":pair[1],"pair_values":pair[2],"ids":ids,"tab":tab}
    if graph is not None:
        p["origin"],p["maps"] = graph
    return p


def classify(m,method,x):
    if method=="pair":
        return lookup(x,m["pair"],m["pair_values"])
    if method=="compiled" and "origin" in m:
        return route(x,m["ids"],m["origin"],m["maps"])
    if method in ("compiled","table"):
        return lookup(x,m["ids"],m["tab"])
    if method=="kernel":
        return (joint(x,m["x"])@m["dual"]).argmax(axis=1)
    require(method=="bp","predictor")
    return (np.maximum(0,features(x)@m["u"])@m["v"]).argmax(axis=1)
