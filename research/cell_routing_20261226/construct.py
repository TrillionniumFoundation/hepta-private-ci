"""Construct hidden ReLU columns by regularized forward selection without hidden gradients."""
from itertools import combinations

import numpy as np

from compact import D, RIDGE
from optimizers import STEPS, adam_steps, loss_grad
from prefix import require

WIDTH = 64
ORDER = ("greedy","random","gaussian","linear","full_bp","output_bp")
STAGES = tuple(x for x in STEPS if 0 < x <= WIDTH)


def packed(x):
    return [int.from_bytes(row.tobytes(),"little") for row in np.packbits(x.T.astype(np.uint8),axis=1)]


def dictionary(x):
    cols = packed(x)
    known = {0,*cols}
    labels, bits = [],[]
    for a,b in combinations(range(x.shape[1]-1),2):
        v = cols[a] & cols[b]
        if v not in known:
            labels.append((a,b))
            bits.append(v)
            known.add(v)
    return cols,labels,bits


def pair_matrix(labels,d):
    matrix = np.zeros((d,len(labels)))
    for k,(a,b) in enumerate(labels):
        matrix[a,k] = matrix[b,k] = 1
        matrix[-1,k] = -1
    return matrix


def warm(x,y):
    return x.T@x + RIDGE*np.eye(x.shape[1]), x.T@y


def fit_output(x,y,u):
    h = np.maximum(x@u,0)
    z = np.column_stack((x,h))
    theta = np.linalg.solve(*warm(z,y))
    d = x.shape[1]
    return [theta[:d],u,theta[d:]]


def normal_rows(groups, masks):
    return np.asarray([[(m&g).bit_count() for g in groups] for m in masks], dtype=float)


def extend(x, y, count, verify=None):
    """Maintain residual cross moments and one Schur pivot for every unused column."""
    d = x.shape[1]
    require(np.all((x==0) | (x==1)) and np.all(x[:,-1]==1) and np.all((y==0) | (y==1)), "bits")
    base,labels,masks = dictionary(x)
    require(len(labels)>=count>0,"dictionary coverage")
    cross = normal_rows(base, masks)
    rhs = normal_rows(packed(y), masks)
    norm = np.asarray([m.bit_count() for m in masks],dtype=float) + RIDGE
    a,b = warm(x,y)
    proj = np.linalg.solve(a, cross.T).T
    residual = rhs - cross@np.linalg.solve(a,b)
    pivot = norm - np.sum(cross*proj,axis=1)
    active = np.ones(len(labels),dtype=bool)
    chosen = []
    for level in range(1,count+1):
        require(np.min(pivot[active]) >= RIDGE-1e-8, "positive Schur complement")
        gain = np.sum(residual*residual,axis=1)/(2*pivot)
        gain[~active] = -np.inf
        best = int(gain.argmax())
        if verify is not None:
            verify(labels,chosen,gain,best)
        chosen.append(labels[best])
        active[best] = False
        col = cross[best]
        v = np.linalg.solve(a,col)
        both = normal_rows([masks[best]],masks).ravel()
        diff = both-cross@v
        step = norm[best]-col@v
        require(abs(step-pivot[best]) < 1e-8, "recursive pivot")
        residual -= diff[:,None]*(residual[best]/step)
        pivot -= diff**2/step
        # The selected row's pivot is no longer used. Give it a valid denominator.
        pivot[~active] = RIDGE
        cross = np.column_stack((cross,both))
        a = np.block([[a,col[:,None]], [col[None,:],norm[best:best+1,None]]])
        b = np.vstack((b,rhs[best]))
        if level in STAGES or level == count:
            theta = np.linalg.solve(a,b)
            yield level,[theta[:d],pair_matrix(chosen,d),theta[d:]]


def arms(name,data,prior):
    if name != "linear":
        yield 0, [prior]
    x, y = data.x.astype(float),np.eye(data.actions)[data.y]
    if name == "linear":
        yield 1, [np.linalg.solve(*warm(x,y))]
    elif name == "greedy":
        yield from extend(x,y,WIDTH)
    elif name in ("random","gaussian"):
        rng = np.random.default_rng(528)
        if name == "random":
            _,labels,_ = dictionary(x)
            order = rng.permutation(len(labels))[:WIDTH]
            u = pair_matrix([labels[i] for i in order],D)
        else:
            u = rng.normal(0,0.1,(D,WIDTH))
        for k in STAGES:
            yield k,fit_output(x,y,u[:,:k])
    else:
        require(name in ("full_bp","output_bp"),"method")
        initial = [prior.copy(),np.random.default_rng(528).normal(0,.1,(D,WIDTH)),
                   np.zeros((WIDTH,data.actions))]
        def gradient(p):
            g = loss_grad(x,y,p)[1]
            if name == "output_bp":
                g[1] -= RIDGE*p[1]
            return g
        for k,p in adam_steps(initial,gradient):
            if k:
                yield k,p
