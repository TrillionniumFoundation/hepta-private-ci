"""Exact grouping of partial permutation observations, no hidden IDs."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from .simulator import K, ROLES, check


PAIRS = tuple(combinations(range(K),2))


def partitions(prefix=(0,)):
    if len(prefix)==K:
        yield prefix
        return
    for k in range(max(prefix)+2):
        yield from partitions((*prefix,k))


ALL = np.array(sorted(partitions(),key=lambda x:(max(x),x)))
TOGETHER = np.array([sum((1<<i) for i,(a,b) in enumerate(PAIRS) if p[a]==p[b])
                     for p in ALL],dtype=np.int64)
PAIRED = np.array([max(row)==3 and np.all(np.bincount(row)==2) for row in ALL])
check(len(ALL)==4140 and PAIRED.sum()==105,"partition inventory")


@dataclass(frozen=True)
class Model:
    index: np.ndarray
    maps: np.ndarray

    def __post_init__(self):
        check(self.index.shape==(K,) and len(self.maps)<=K and
              ((0<=self.index)&(self.index<len(self.maps))).all(),"unknown role")
        check(self.maps.shape==(len(self.maps),K) and
              np.all(np.sort(self.maps,axis=1)==np.arange(K)),"bad permutation")

    def table(self):
        return self.maps[self.index]


def partial(rows):
    # Inputs and outputs have their own uniqueness constraints.
    forward = np.full((K,K),-1,dtype=int)
    reverse = np.full_like(forward,-1)
    for a,b,x,z,y in rows:
        for t,u,v in ((a,x,z),(b,z,y)):
            if forward[t,u] not in (-1,v) or reverse[t,v] not in (-1,u):
                return None
            forward[t,u],reverse[t,v] = v,u
    return forward,reverse


def conflicts(observations):
    bad = np.zeros((K,K),dtype=bool)
    for table in observations:
        x,y = table[:,None,:],table[None,:,:]
        bad |= ((x>=0)&(y>=0)&(x!=y)).any(axis=2)
    return sum((1<<i) for i,(a,b) in enumerate(PAIRS) if bad[a,b])


def group(observations,pairs=False):
    feasible = (TOGETHER & conflicts(observations))==0
    if pairs:
        feasible &= PAIRED
    choices = np.flatnonzero(feasible)
    check(len(choices)>0,"incompatible pair prior")
    best = ALL[choices[0]]
    tied = int((ALL[choices].max(axis=1)==best.max()).sum())
    return best.copy(),tied


def complete(assignments,observations):
    forward,_ = observations
    maps = []
    for k in range(int(max(assignments))+1):
        rows = forward[assignments==k]
        merged = rows.max(axis=0)
        check(((rows<0)|(rows==merged)).all(),"group conflict")
        left = np.setdiff1d(np.arange(K),merged)
        check((merged<0).sum()==len(left),"non-injective")
        merged[merged<0] = left
        maps.append(merged)
    return Model(assignments.copy(),np.stack(maps))


def infer(rows):
    observations = partial(rows)
    check(observations is not None,"invalid demonstration")
    best,tied = group(observations)
    paired,n_pair = group(observations,True)
    models = dict(learned=complete(best,observations),pairs=complete(paired,observations),
                  unpooled=complete(np.arange(K),observations))
    return models,dict(minima=tied,pair_minima=n_pair,groups=len(models["learned"].maps),
                       slots=int((observations[0]>=0).sum()))


def unordered(rows):
    # Neither record order nor tuple insertion order should hint at orientation.
    rows = tuple(sorted(rows))
    options = []
    split_count = 0
    for ids in combinations(range(K),K//2):
        first = set(ids)
        if any((a in first)==(b in first) for a,b,*_ in rows):
            continue
        split_count += 1
        oriented = [(a,b,x,z,y) if a in first else (b,a,x,z,y) for a,b,x,z,y in rows]
        obs = partial(oriented)
        if obs is None:
            continue
        labels,ways = group(obs)
        options.append((int(max(labels))+1,tuple(labels),ids,ways,obs))
    check(options,"no orientation")
    k,index,first,_,obs = min(options,key=lambda choice:choice[:3])
    count = sum(t[3] for t in options if t[0]==k)
    return complete(np.array(index),obs),first,dict(type_cuts=split_count,
                           consistent_cuts=len(options),minima=count)


def same_partition(a,b):
    return bool(np.array_equal(a[:,None]==a[None,:],b[:,None]==b[None,:]))
