"""Exact integer checks for the retrospective effect of multiplicative evidence gates."""
from collections import Counter
from itertools import product
import json
from math import prod
from pathlib import Path
import sys

from circuit import Circuit, digest
import cross
from evaluate import gain, require
from replay import read, same
import shared

THRESHOLDS = (20, 20*768*2*3)


def minimum(factor, unit, barrier):
    n = 0
    while factor**n < barrier*unit**n:
        n += 1
    return n


def minimum_mixture(x, barrier):
    n = 0
    while sum((68+j*x)**n for j in range(1,5)) < 4*barrier*68**n:
        n += 1
    return n


def histogram(b, parent, candidate):
    h = Counter()
    for i,(n,w,l,_,_) in enumerate(b):
        side = (candidate>>i & 1)-(parent>>i & 1)
        if side:
            h[15*side] += w
            h[-17*side] += l
            h[-side] += n-w-l
    return +h


def gates(h, barrier):
    m = sum(h.values())
    delta = sum(x*n for x,n in h.items())
    require(0 not in h and all(-17 <= x <= 17 for x in h), "range")
    total = sum(prod((68+j*x)**n for x,n in h.items()) for j in range(1,5))
    denominator = 4*68**m
    positive = prod((17+max(x,0))**n for x,n in h.items())
    coarse = 2**m
    require(0 <= total*17**m <= denominator*positive <= denominator*17**m*coarse,
            "ordered upper bounds")
    if delta <= 0:
        require(total <= denominator, "negative sum cannot clear")
    return dict(positive=int(delta>0), impossible_by_count=int(coarse < barrier),
                impossible_by_gains=int(positive < barrier*17**m),
                impossible_by_savings=int(max(h,default=0) <= 1 and 18**m < barrier*17**m),
                adopt=int(delta>0 and total >= barrier*denominator))


def exhaustive():
    # Check the running mean identity for the four fair-bet products.
    paths = 0
    for n in range(1, 11):
        gains = []
        for signs in product((-17,17), repeat=n):
            h = Counter(signs)
            result = gates(h, 20)
            raw = [prod(68+j*x for x in signs) for j in range(1,5)]
            same(result["adopt"], int(sum(raw) >= 80*68**n), "integer comparison")
            gains.append(sum(raw))
            paths += 1
        same(sum(gains), len(gains)*4*68**n, "mean-one identity")
    return paths


def run(root, replay, lib):
    same(digest(lib), read("shared_lock.json")["kernel"], "kernel")
    api = Circuit(replay)
    same(api.libs, read("shared_lock.json")["native"], "libraries")
    data = dict(cross.sources(root, replay, api))
    training = cross.train({k:v[:, :, :2].copy() for k,v in data.items()}, api, shared.load(lib))
    frozen = read("cross.json")
    rows = {}
    for parent in cross.PARENTS:
        for j, rule in enumerate(cross.RULES):
            counters = {str(t): Counter() for t in THRESHOLDS}
            opportunities, baseline, default_gain = 0, 0, 0
            for name in cross.NAMES:
                for index, (p, offers, b_gain) in enumerate(training[name][parent]):
                    q = offers[j]
                    b, c = data[name][index//2, index%2, 1:].tolist()
                    h = histogram(b, p, q)
                    same(sum(x*n for x,n in h.items()), b_gain[j], "B")
                    if q == p:
                        continue
                    opportunities += 1
                    baseline += int(b_gain[j]>0)
                    actions = {str(t):gates(h, t) for t in THRESHOLDS}
                    holdout = [r[:4] for r in c]
                    delta = gain(holdout,q)-gain(holdout,p)
                    default_gain += delta*int(b_gain[j]>0)
                    for k, item in actions.items():
                        item.update(net=delta*item["adopt"],
                                    harmful=int(item["adopt"] and delta<0),
                                    useful=int(item["adopt"] and delta>0))
                        counters[k].update(item)
            old = frozen["overall"][parent][rule]
            same([opportunities,baseline,default_gain], [old[k] for k in ("offers","adopted","actual")],
                 "original selection")
            rows[parent+"/"+rule] = dict(offers=opportunities, strict_positive=baseline,
                                         old=default_gain, thresholds=counters)
    return dict(post_hoc=True, rows=rows, fair_paths=exhaustive(),
                necessary={str(t):dict(any_change=minimum(2,1,t), only_savings=minimum(18,17,t),
                                       mixture_plus17=minimum_mixture(17,t),
                                       mixture_plus1=minimum_mixture(1,t))
                           for t in THRESHOLDS})


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
