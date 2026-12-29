"""A local byte model with a finite-state UTF-8 support and a positive floor."""
import numpy as np

from chapter_replication import check
from heads_route import counts,posterior
from prefix_kernel import starts

FLOOR = 1/256
SUPPORT = (frozenset((*range(128),*range(194,245))),frozenset(range(128,192)),
           frozenset(range(160,192)),frozenset(range(128,160)),
           frozenset(range(144,192)),frozenset(range(128,144)))
LETTER = frozenset(b" abcdefghijklmnopqrstuvwxyz")
MASS = tuple(tuple((1/32+.5*(x in LETTER) if j==0 else .5) if x in valid else 0.
             for x in range(256)) for j,valid in enumerate(SUPPORT))
TOTAL = tuple(map(sum,MASS))
MEMBER = tuple(tuple(i for i,s in enumerate(SUPPORT) if b in s) for b in range(256))
METHODS = ("nine","six","local","previous")


def advance(kind,left,b):
    if left and b in SUPPORT[kind]:
        return (1,left-1) if left>1 else (0,0)
    if b<194 or b>244:
        return 0,0
    if b<224:
        return 1,1
    if b<240:
        return (2 if b==224 else 3 if b==237 else 1),2
    return (4 if b==240 else 5 if b==244 else 1),3


def local(rows):
    for s in rows:
        hist = [0]*256
        mass = list(TOTAL)
        k,left = 0,0
        for j,x in enumerate(s):
            if j:
                p = (hist[x]+MASS[k][x])/mass[k] if x in SUPPORT[k] else 0.
                yield (1-FLOOR)*p+FLOOR/256
            hist[x] += 1
            for idx in MEMBER[x]:
                mass[idx] += 1
            k,left = advance(k,left,x)


def evaluate(docs,lens,p,w):
    check(len(docs)==len(lens) and lens.tolist()==[len(x)-1 for x in docs] and
          w.shape==(5,7) and np.all(w>=0) and np.all(abs(w.sum(axis=1)-1.)<=1.e-12),
          "input")
    u = np.fromiter(local(docs),dtype="<f8")
    old = np.fromiter(counts(docs),dtype="<f8")
    five = p@w.T
    g = p[:,6]
    six = np.column_stack((five,u))
    nine = np.column_stack((six,g,.75*g+.25*u,.5*g+.5*u))
    comp = np.column_stack((five,old))
    check(len(u)==len(p) and min(u)>=FLOOR/256 and max(u)<=1.,"U")
    a,q,bound = posterior(nine,lens)
    b = posterior(six,lens)[0]
    c = np.add.reduceat(-np.log(u),starts(lens))
    d = posterior(comp,lens)[0]
    return np.column_stack((a,b,c,d)),q,bound
