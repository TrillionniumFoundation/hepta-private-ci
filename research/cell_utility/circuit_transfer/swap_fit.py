"""Pairwise strictly improving exchanges. Scores use each service endpoint's own trials."""
from fractions import Fraction as Q
from itertools import combinations,permutations
import json
from pathlib import Path
import sys

import swap_data as data
from swap_data import check

V = range(4)
GRAPHS = tuple(g for g in permutations(V) if all(i!=j for i,j in enumerate(g)))
PAIRS = tuple(combinations(V,2))


def label(g):
    return "".join(map(str,g))


def ordinal(g):
    return GRAPHS.index(g)


def mask(i,j):
    return (1<<i)|(1<<j)


def local(episodes):
    scores = [[[Q() for _ in V] for _ in V] for _ in V]
    exposure = [[0 for _ in V] for _ in V]
    check(episodes and len(episodes)%4==0,"complete")
    for index,ep in enumerate(episodes):
        i = index%4
        for v in ep:
            state = v&3
            exposure[state][i] += 1
            for j in V:
                if data.hit(v,mask(i,j)):
                    scores[state][i][j] += Q(1,len(ep)*(len(episodes)//4))
    return scores,exposure


def possible(pay,g):
    for i,j in PAIRS:
        if g[i]==j or g[j]==i:
            continue
        a,b = pay[i][g[j]]-pay[i][g[i]],pay[j][g[i]]-pay[j][g[j]]
        if a>=0 and b>=0 and a+b>0:
            other = list(g)
            other[i],other[j] = g[j],g[i]
            yield tuple(other)


def converge(pay,start):
    path = [start]
    while True:
        nxt = next(possible(pay,path[-1]),None)
        if nxt is None:
            return path
        check(nxt in GRAPHS and nxt not in path,"cycle")
        path.append(nxt)


def total(pay,g):
    return sum(pay[i][g[i]] for i in V)


def best(pay):
    return max(GRAPHS,key=lambda g:total(pay,g))


def greedy(pay):
    return tuple(max((j for j in V if j!=i),key=lambda j:pay[i][j]) for i in V)


def freeze(episodes):
    scores,exposure = local(episodes)
    blind = [[sum(scores[k][i][j] for k in V) for j in V] for i in V]
    paths = [[list(map(ordinal,converge(pay,g))) for g in GRAPHS] for pay in scores+[blind]]
    opt = [ordinal(best(pay)) for pay in scores]
    free = [label(greedy(pay)) for pay in scores]
    payoffs = [[[str(x) for x in row] for row in matrix] for matrix in scores]
    return dict(source=data.digest(episodes),n=len(episodes),exposure=exposure,
                paths=paths,opt=opt,free=free,scores=payoffs)


def run(root):
    return [freeze(eps) for fold,c,eps in data.stream(root,data.cells(root),1)]


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
