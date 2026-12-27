"""Arrival order and held-panel activation on an unchanged public student."""
from itertools import product
from math import comb
from pathlib import Path
import json
import sys

ALL = tuple(range(8))
ENDS = (0,232,452,665,864)
EDGES = tuple((i,j) for i in ALL for j in range(i+1,8) if (j^i).bit_count()==1)


def check(val):
    if not val:
        raise ValueError("inconsistent mask or activation result")


def choices(allow_wait):
    menu = [[0]]+[[j for j in range(int(not allow_wait),i+1) if j&i==j] for i in range(1,7)]+[[7]]
    return tuple(product(*menu))


def readout(raw,first):
    check(len(raw)==8640 and first in (0,4))
    return [[tuple((v>>k)&1 for v in raw[i+first:i+10]) for i in range(0,len(raw),10)] for k in ALL]


def scores(table):
    return [list(map(sum,zip(*part))) for part in table]


def decide(values,wait):
    edges = EDGES if wait else EDGES[3:]
    largest = [[max(x-y for x,y in zip(a,b)) for b in values] for a in values]
    num = list(map(sum,values))
    candidates = choices(wait)
    best = None
    feasible = 0
    for f in candidates:
        loss = max(0,max(largest[f[i]][f[j]] for i,j in edges))
        feasible += int(loss==0)
        key = (loss,f[1:].count(0),-sum(num[j] for j in f[1:]),f)
        if best is None or key<best:
            best = key
    loss,stopped,negative,chosen = best
    return dict(chosen=list(chosen),feasible=feasible,enumerated=len(candidates),deferred=stopped,
                loss=loss,total=-negative,raw=sum(num[1:]),cost=sum(num[1:])+negative)


def single(w,l):
    n = w+l
    check(0<=n<=4096)
    return 20*sum(comb(n,j) for j in range(w,n+1))<=2**n


def audit(table,f,include_start):
    rows = []
    passed = declines = tested = protected = down_edges = worst = 0
    for i,j in EDGES:
        if not include_start and i==0:
            continue
        a,b = f[i],f[j]
        if a==b:
            protected += 1
            continue
        comparisons = []
        for x,y in zip(zip(*table[a]),zip(*table[b])):
            wins = sum(q>p for p,q in zip(x,y))
            losses = sum(q<p for p,q in zip(x,y))
            comparisons.append([wins,losses])
            tested += 1
            declines += int(wins<losses)
            passed += int(single(wins,losses))
            worst = min(worst,wins-losses)
        down_edges += int(any(x<y for x,y in comparisons))
        rows.append([i,j,a,b,comparisons])
    num = list(map(sum,scores(table)))
    return dict(unchanged=protected,changed=len(rows),tested=tested,passes=passed,worst=worst,
                declines=declines,bad_edges=down_edges,accepted=tested==passed,edges=rows,
                delta=sum(num[f[j]]-num[j] for j in range(1,8)))


def split(table):
    result = []
    for a,b in zip(ENDS,ENDS[1:]):
        train = [row[:a]+row[b:] for row in table]
        test = [row[a:b] for row in table]
        sel = decide(scores(train),True)
        result.append(dict(selection=sel,full=audit(test,ALL,True),wait=audit(test,sel["chosen"],True)))
    return result


def replay(raw):
    result = {}
    for first in (4,0):
        table = readout(raw,first)
        v = scores(table)
        result[str(10-first)] = dict(counts=v,nonempty=decide(v,False),
            including_start=decide(v,True),chain=audit(table,ALL,False),raw=audit(table,ALL,True),
            held=split(table))
    return result


if __name__=="__main__":
    stream = bytes.fromhex(sys.stdin.read().strip())
    print(json.dumps(replay(stream),sort_keys=True,separators=(",",":")))
