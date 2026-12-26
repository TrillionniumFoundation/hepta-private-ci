"""Fit without rows on a host holding the sum of per-source intersection counts."""
from collections import defaultdict
from itertools import combinations

import numpy as np

from compact import RIDGE, D
from construct import WIDTH, pair_matrix
from fourth_frame import BITS
from prefix import require

BASES = [(k,) for k in range(BITS)]+[()]


def meet(x,y):
    return tuple(sorted(set(x+y)))


def columns(hist):
    # A binary column is equal to another iff their support sizes and overlap coincide.
    seen = defaultdict(list)
    for f in BASES:
        seen[hist[f]].append(f)
    valid = []
    for pair in combinations(range(BITS),2):
        n = hist[pair]
        if n and all(hist[meet(pair,f)] != n for f in seen[n]):
            seen[n].append(pair)
            valid.append(pair)
    return valid


def block(hist, rows, cols):
    return np.asarray([[hist[meet(x,y)] for y in cols] for x in rows],dtype=float)


def targets(hist,rows,actions):
    return np.asarray([[hist[x+(BITS+k,)] for k in range(actions)] for x in rows],dtype=float)


def frozen_readout(hist,selected,actions):
    basis = BASES+selected
    a = block(hist,basis,basis)+RIDGE*np.eye(len(basis))
    w = np.linalg.solve(a,targets(hist,basis,actions))
    return [w[:D],pair_matrix(selected,D),w[D:]]


def choose(hist,actions,count=WIDTH):
    pairs = columns(hist)
    require(len(pairs)>=count>0, "choices")
    cross = block(hist,pairs,BASES)
    rhs = targets(hist,pairs,actions)
    norm = cross[:,-1]+RIDGE
    a = block(hist,BASES,BASES)+RIDGE*np.eye(D)
    b = targets(hist,BASES,actions)
    proj = np.linalg.solve(a,cross.T).T
    residual = rhs-cross@np.linalg.solve(a,b)
    pivot = norm - np.sum(cross*proj,axis=1)
    active = np.ones(len(pairs),dtype=bool)
    selected = []
    for _ in range(count):
        require(np.min(pivot[active])>=RIDGE-1e-8,"pivot")
        gains = np.sum(residual**2,axis=1)/(2*pivot)
        gains[~active] = -np.inf
        j = int(gains.argmax())
        active[j] = False
        selected.append(pairs[j])
        col = cross[j]
        v = np.linalg.solve(a,col)
        both = np.array([hist[meet(x,pairs[j])] for x in pairs],dtype=float)
        diff = both-cross@v
        s = norm[j]-col@v
        require(abs(pivot[j]-s)<1e-8,"Schur consistency")
        residual -= diff[:,None]*(residual[j]/s)
        pivot -= diff**2/s
        pivot[~active] = RIDGE
        cross = np.column_stack((cross,both))
        a = np.block([[a,col[:,None]],[col[None,:],norm[j:j+1,None]]])
        b = np.vstack((b,rhs[j]))
    params = frozen_readout(hist,selected,actions)
    require(np.max(np.abs(np.linalg.solve(a,b)-np.vstack((params[0],params[2]))))<1e-10,
            "fresh solve")
    return selected,params
