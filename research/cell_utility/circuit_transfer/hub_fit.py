"""Compute all candidate-set envelopes on the training panel, using no held outcomes."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
from math import lcm
import json
import sys

import numpy as np
from verified_graph import split,validate,require,HERE
from calls_fit import observations,PRIOR

REMOVALS = (-1,0,1,2,3)
TARGET = F(19,20)
N = 10
ALL = (1<<N)-1


def members(mask):
    return tuple(i for i in range(N) if mask>>i&1)


def active(absent):
    return [i for i in range(N) if i%4!=absent]


def tables(p,idx):
    require(len(p.clients)==N and list(p.clients)==sorted(p.clients),"paired order")
    count,sums = observations(p,idx)
    a = count.sum(1)
    utility = a[:,None,None]*sums+PRIOR*sums.sum(1)[:,None,:]
    utility = np.maximum(0,utility)
    utility[np.arange(N),:,np.arange(N)] = 0
    weights = [[F(int(v),int(t)*(int(v)+PRIOR)) if t else F(0) for v in row]
               for t,row in zip(a,count)]
    scale = lcm(*(v.denominator for row in weights for v in row))
    choice = np.full((ALL+1,N,5),-1,dtype=np.int8)
    scores = np.zeros((ALL+1,N,5),dtype=np.int64)
    for mask in range(1,ALL+1):
        last = mask.bit_length()-1
        prev = mask^(1<<last)
        wins = utility[:,:,last]>scores[prev]
        scores[mask] = np.maximum(scores[prev],utility[:,:,last])
        choice[mask] = np.where(wins,last,choice[prev])
    scaled = [[[int(x)*int(w*scale) for x,w in zip(r,weights[i])]
               for i,r in enumerate(M)] for M in scores]
    values = [[sum(v) for v in M] for M in scaled]
    scenarios = {}
    policies = {}
    for absent in REMOVALS:
        ids = active(absent)
        bits = sum(1<<i for i in ids)
        reduced = [m&bits for m in range(ALL+1)]
        policies[absent] = choice[reduced][:,ids,:]
        scenarios[absent] = [sum(values[m][j] for j in ids) for m in reduced]
    return scenarios,policies,scale


def ratios(s):
    return [tuple(F(s[m][j],s[m][-1]) if s[m][-1] else F(1) for m in REMOVALS)
            for j in range(ALL+1)]


def greedy(rat):
    objective = [sum(min(TARGET,r) for r in row) for row in rat]
    path = [0]
    while min(rat[path[-1]])<TARGET:
        now = path[-1]
        arms = [now|(1<<j) for j in range(N) if not (now>>j)&1]
        win = max(arms,key=objective.__getitem__)
        require(objective[win]>objective[now],"stalled")
        path.append(win)
    return path


def solve(p,idx):
    values,phi,scale = tables(p,idx)
    r = ratios(values)
    worst = [min(t) for t in r]
    complete = values[-1]
    ranking = sorted(range(N),key=lambda i:-complete[1<<i])
    full,safe,single = [],[],[]
    for k in range(N+1):
        masks = [sum(1<<i for i in x) for x in combinations(range(N),k)]
        full.append(max(masks,key=complete.__getitem__))
        safe.append(max(masks,key=lambda m:(worst[m],complete[m])))
        single.append(sum(1<<i for i in ranking[:k]))
    target = next(k for k,m in enumerate(safe) if worst[m]>=TARGET)
    path = greedy(r)
    residual = [sum(max(F(0),TARGET-x) for x in r[m]) for m in path]
    for a,b in zip(residual,residual[1:]):
        require(target*b<=(target-1)*a,"greedy certificate")
    report = dict(k=target,robust=safe,uninterrupted=full,singletons=single,
                  robust_worst=[str(worst[m]) for m in safe],greedy=path,
                  residual=[str(v) for v in residual],threshold=str(TARGET),
                  scenario_values=[str(F(v[-1],scale)) for v in values.values()],
                  values_sha256=sha256(json.dumps(values,sort_keys=True).encode()).hexdigest(),
                  rank_ids=list(p.clients),scale=str(scale),
                  policy_sha256=[sha256(q.tobytes()).hexdigest() for q in phi.values()])
    return report,phi


def transfers(panels):
    for key,g,p,idx,t,held in split(panels):
        if g=="all" and key.startswith("transfer_"):
            yield key,p,idx,t,held


if __name__=="__main__":
    _,panels = validate(sys.argv[1])
    out = {k:solve(p,idx)[0] for k,p,idx,_,_ in transfers(panels)}
    print(json.dumps(out,sort_keys=True,indent=2))
