"""Streaming agreement, positive feedback, and exact five-row separation counting."""
from itertools import combinations

import numpy as np

from ....data import require
from .. import fit
from ..factors.model import consensus
from ..factors.training import SYNTHETIC


def initial():
    return np.ones((9,18),bool)


def decision(live,bits):
    d = fit.dictionary(np.asarray([bits],bool))
    return int(consensus(d,~live)[0])


def learn(live,bits,actions,verified):
    if not verified:
        return live.copy()
    d = fit.dictionary(np.asarray([bits],bool))[0]
    return live & (fit.BITS[actions][:,None]==d[None,:])


def coverage(live):
    return int((consensus(SYNTHETIC,~live)>=0).sum())


def separate(x):
    """Count all unordered five-row subsets using exact set intersections."""
    d = fit.dictionary(np.asarray(x,bool))
    n = len(d)
    require(n>=5,"at least five rows")
    pairs = tuple(combinations(range(d.shape[1]),2))
    witnesses = [0]*len(pairs)
    covers = []
    for i,row in enumerate(d):
        covered = 0
        for j,(a,b) in enumerate(pairs):
            if row[a]!=row[b]:
                covered |= 1<<j
                witnesses[j] |= 1<<i
        covers.append(covered)
    universe = (1<<len(pairs))-1
    chosen = None
    count = 0
    for a,b,c,e in combinations(range(n-1),4):
        remaining = universe^(covers[a]|covers[b]|covers[c]|covers[e])
        available = (1<<n)-(1<<(e+1))
        while available and remaining:
            bit = remaining & -remaining
            available &= witnesses[bit.bit_length()-1]
            remaining ^= bit
        if available and chosen is None:
            chosen = (a,b,c,e,(available&-available).bit_length()-1)
        count += available.bit_count()
    return count,chosen
