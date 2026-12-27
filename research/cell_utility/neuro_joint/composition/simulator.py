"""A tiny reversible tool simulator. No external resources or agent traces."""
from dataclasses import dataclass
from itertools import product

import numpy as np


K = 8
ROLES = 4
SEEDS = tuple(range(2412500,2412532))
BUDGETS = (2,4,6,32)


def check(ok,message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class World:
    aliases: np.ndarray
    maps: np.ndarray

    def __post_init__(self):
        check(self.aliases.shape==(K,) and np.array_equal(np.sort(self.aliases),
              np.repeat(np.arange(ROLES),2)),"aliases")
        check(self.maps.shape==(ROLES,K) and
              (np.sort(self.maps,axis=1)==np.arange(K)).all() and
              len(np.unique(self.maps,axis=0))==ROLES,"distinct permutations")

    def types(self):
        return np.flatnonzero(self.aliases<2),np.flatnonzero(self.aliases>=2)

    def relabel(self,offset):
        moved = self.maps.copy()
        moved[:2] = (moved[:2]+offset)%K
        moved[2:] = self.maps[2:,(np.arange(K)-offset)%K]
        return World(self.aliases.copy(),moved)


def world(seed):
    rng = np.random.default_rng([seed,0])
    maps = []
    while len(maps)<ROLES:
        row = rng.permutation(K).tolist()
        if row not in maps:
            maps.append(row)
    return World(rng.permutation(np.repeat(np.arange(ROLES),2)),np.array(maps))


@dataclass(frozen=True)
class Demo:
    first: int
    second: int
    x: int
    z: int
    y: int

    def unordered(self):
        return min(self.first,self.second),max(self.first,self.second),self.x,self.z,self.y

    def terminal(self):
        return self.first,self.second,self.x,self.y


def programs(types,seed,budget):
    # No key transitions determine the demonstration set.
    a,b = types
    check(budget in BUDGETS,"budget")
    if budget==32:
        return list(product(a,b,range(K)))
    rng = np.random.default_rng([seed,budget,1])
    start = np.concatenate([rng.permutation(K)[:budget] for i in a])
    return list(zip(np.repeat(a,budget),rng.permutation(np.repeat(b,budget)),start,strict=True))


def demos(w,inputs):
    table = w.maps[w.aliases]
    rows = []
    for a,b,x in inputs:
        z = table[a,x]
        rows.append(Demo(*map(int,(a,b,x,z,table[b,z]))))
    check(len(set(rows))==len(rows),"duplicate training row")
    return tuple(rows)


def tasks(depth):
    check(depth in (3,4),"held length")
    grid = np.indices((K,)*(depth+1),dtype=np.int64).reshape(depth+1,-1)
    return grid[0],grid[1:].T


def execute(table,x,word,variant="normal"):
    """Feed the previous predicted key to the next instruction."""
    check(variant in ("normal","reset","sort","corrupt"),"handoff")
    y = x
    history = []
    if variant=="sort":
        word = np.sort(word,axis=1)
    for i,token in enumerate(word.T):
        if variant=="reset":
            y = x
        elif variant=="corrupt" and i==1:
            y = (y+1)%K
        y = table[token,y]
        history.append(y)
    return np.stack(history,axis=1)
