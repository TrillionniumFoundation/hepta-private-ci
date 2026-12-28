"""Unconstrained grouping by historical probability weights on a small fixed roster."""
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from prefix import root
from .groups import TYPES,stream3
from .online import metrics,play,soft
from .study import fit

SCALE = 10**12


def edge_units(weights):
    q = np.asarray(weights)
    n = len(q)
    require(1<=n<=12 and q.shape==(n,n) and np.all(q>=0) and
            np.all(np.abs(q.sum(axis=1)-1)<1e-12),"graph")
    a = np.rint((q+q.T-2/n)*SCALE).astype(np.int64)
    np.fill_diagonal(a,0)
    return a


def optimize(weights):
    edge = edge_units(weights)
    n = len(edge)
    full = 2**n-1
    scores = [0]*(full+1)
    members = [() for _ in range(full+1)]
    for s in range(1,full+1):
        low = s&-s
        bit = low.bit_length()-1
        tail = s^low
        members[s] = (bit,)+members[tail]
        scores[s] = scores[tail]+sum(int(edge[bit,j]) for j in members[tail])
    # Top two distinct partitions, ranked by exact integer score; no preassigned number.
    @lru_cache(None)
    def top(s):
        if not s:
            return ((0,()),)
        pivot = s&-s
        rest = s^pivot
        block = rest
        first = second = None
        while True:
            group = pivot|block
            for value,key in top(rest^block):
                obj = value-scores[group]
                if second is not None and obj>second[0]:
                    continue
                candidate = obj,((len(members[group]),members[group]),)+key
                if first is None or candidate<first:
                    second,first = first,candidate
                elif second is None or candidate<second:
                    second = candidate
            if not block:
                break
            block = (block-1)&rest
        return (first,) if second is None else (first,second)
    best = top(full)
    exact = -best[0][0]
    gap = best[1][0]+exact if len(best)>1 else None

    def pick(s,budget):
        if not s:
            return ()
        pivot = s&-s
        rest = s^pivot
        block = rest
        possible = []
        while True:
            group = pivot|block
            if scores[group]-top(rest^block)[0][0]>=budget:
                possible.append(group)
            if not block:
                break
            block = (block-1)&rest
        g = min(possible,key=lambda u:(len(members[u]),members[u]))
        return (members[g],)+pick(s^g,budget-scores[g])
    chosen = pick(full,exact-1)
    actual = sum(int(edge[i,j]) for group in chosen for i,j in combinations(group,2))
    require(exact-1<=actual<=exact,"tie")
    return chosen,dict(max_units=exact,achieved_units=actual,runner_up_gap_units=gap,
                       sizes=sorted(map(len,chosen)))


def membership(groups,truth):
    pairs = {(i,j) for g in groups for i,j in combinations(g,2)}
    real = {(i,j) for i,j in combinations(range(len(truth)),2) if truth[i]==truth[j]}
    common = len(pairs&real)
    chance = len(pairs)*len(real)/(len(truth)*(len(truth)-1)/2)
    denom = (len(pairs)+len(real))/2-chance
    return dict(ari=(common-chance)/denom if denom else float(pairs==real),
                exact=pairs==real,in_group=len(pairs),correct=common)


def solution(tasks,truth,cut=57):
    log,_,_ = play(tasks[:cut],8)
    groups,info = optimize(log["final"])
    return groups,dict(info,**membership(groups,truth))


def suffix(tasks,groups):
    n = len(tasks[0])
    mask = np.zeros((n,n))
    for g in groups:
        mask[np.ix_(g,g)] = 1/len(g)
    require(np.allclose(mask.sum(axis=1),1),"partition")
    hist = np.zeros((n,12))
    link = np.zeros((n,n))
    stale = soft(hist)
    logs = []
    for t,batch in enumerate(tasks):
        own = soft(hist)
        q = soft(link)
        table = []
        for i,(x,y) in enumerate(batch):
            p = stale.copy()
            p[i] = own[i]
            table.append((x@p.T,x,y))
        result = []
        for i,(v,x,y) in enumerate(table):
            require(len(y)>0,"missing")
            pred = v@mask[i],v[:,i],v.mean(axis=1),v@q[i]
            result.append([metrics(a,y) for a in pred])
            hist[i] += ((x-y[:,None])**2).mean(axis=0)
            link[i] += ((v-y[:,None])**2).mean(axis=0)
        if t>=57:
            logs.append(result)
        if (t+1)%8==0:
            stale = soft(hist)
    return np.asarray(logs)


def summarize(log):
    rng = np.random.default_rng(241226111)
    sample = rng.integers(0,len(log),size=(4000,len(log)))
    result = {}
    passed = True
    for i,key in enumerate(("group","self","uniform","linked")):
        loss,hit = log[:,:,i].mean(axis=(0,1))
        result[key] = dict(brier=float(loss),accuracy=float(hit))
        if i:
            d = (log[:,:,0,0]-log[:,:,i,0]).mean(axis=1)
            lo,hi = np.quantile(d[sample].mean(axis=1),[.025,.975])
            result["minus_"+key] = dict(delta=float(d.mean()),interval=[float(lo),float(hi)])
            passed = passed and hi<0 and d.mean()<0
    return dict(result,passes=bool(passed and result["group"]["accuracy"]>=result["self"]["accuracy"]))


def analyze(tasks,truth,shifts):
    groups,main = solution(tasks,truth)
    logs = suffix(tasks,groups)
    per = {name:summarize(logs[:,np.array(truth)==i]) for i,name in enumerate(TYPES)}
    prefix = {str(k):solution(tasks,truth,k)[1] for k in (8,16,32,57,80,114)}
    subsets = {}
    for size in (1,2):
        for channels in combinations(range(3),size):
            indices = [i for i,s in enumerate(truth) if s in channels]
            sub = [[batch[i] for i in indices] for batch in tasks]
            ids = [truth[i] for i in indices]
            case,info = solution(sub,ids)
            subsets["+".join(TYPES[i] for i in channels)] = dict(
                partition=info,metrics=summarize(suffix(sub,case)))
    orders = []
    for seed in range(8):
        p = np.random.default_rng(241226500+seed).permutation(len(tasks))
        orders.append(solution([tasks[i] for i in p],truth)[1])
    # Within each source, shift the four trials by different phase offsets.
    shifted = [[tasks[(t+shifts[i])%len(tasks)][i] for i in range(12)] for t in range(len(tasks))]
    return dict(main=main,panels=per,prefix=prefix,subsets=subsets,orders=orders,
                shifted=solution(shifted,truth)[1],passes=all(v["passes"] for v in per.values()))


def run(chain,toolchain,compiler,archive,folder,bin_dir):
    maps,heads,info = fit(chain,toolchain,compiler,archive,bin_dir)
    data = [stream3(folder,t,bin_dir,maps,heads) for t in TYPES]
    require(all(a==data[0][0] for a,_ in data),"different tasks")
    order = sorted(range(12),key=lambda k:root(["order-12-v1",k]))
    truth = [k//4 for k in order]
    tasks = [[data[j//4][1][i][j%4] for j in order] for i in range(114)]
    return dict(analyze(tasks,truth,[(j%4)*29 for j in order]),solver=info)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
