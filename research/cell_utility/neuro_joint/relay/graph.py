"""Each entry gives the sender to an endpoint. Incoming edges form a permutation."""
from collections import Counter
from itertools import permutations

import numpy as np

from .model import D,BASE,check


def validate(g):
    check(np.array_equal(np.sort(g),BASE) and (g!=BASE).all(),"non-simple assignment")
    return g


def ring(order):
    g = np.empty_like(BASE)
    g[order] = np.roll(order,1)
    return validate(g)


def components(g):
    seen = set()
    blocks = []
    for seed in range(D):
        if seed not in seen:
            j = seed
            block = set()
            while j not in block:
                block.add(j)
                j = int(g[j])
            seen.update(block)
            blocks.append(tuple(sorted(block)))
    return tuple(blocks)


def sizes(g):
    return "-".join(str(n) for n in sorted(map(len,components(g))))


def proposal(g,mode,rng):
    # Uniform unordered pair. Rejection for free assignments excludes
    # all self-edge producing swaps without rescoring or touching labels.
    while True:
        i,j = rng.choice(D,2,replace=False)
        if mode=="free" and (g[i]==j or g[j]==i):
            continue
        q = g.copy()
        q[i],q[j] = g[j],g[i]
        if mode=="ring":
            # Relabeling two endpoints is swapping two ring positions.
            ri,rj = np.where(q==i)[0][0],np.where(q==j)[0][0]
            q[ri],q[rj] = j,i
        return validate(q)


def relabel(g,seed,kind):
    rng = np.random.default_rng([seed,3,kind])
    for _ in range(50000):
        names = rng.permutation(D)
        changed = np.empty_like(g)
        changed[names] = names[g]
        if (changed!=g).all():
            check(sizes(g)==sizes(changed),"component distribution changed")
            return validate(changed)
    raise ValueError("relabel failure")


def enumerate_partitions():
    reference = Counter()
    for g in permutations(range(D)):
        if all(j!=v for j,v in enumerate(g)):
            reference[sizes(g)] += 1
    return dict(sorted(reference.items()))


def overlap(a,b):
    return int((a==b).sum())


def labels(g):
    return [int(v) for v in g]
