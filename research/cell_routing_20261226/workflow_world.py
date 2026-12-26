"""A discrete six-context environment. Learners receive only current observations."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from prefix import require

WORLDS = 32
TASKS = 512
CONTEXTS = 6
WIDTH = 8
STAGES = 3
ALPHABET = 4
PAIRS = np.array(list(combinations(range(WIDTH),2)))
USERS = (1,2,4,8,16)
QUERIES = 96
CHUNK = 8


def rng(index,space):
    # Independent substreams for parameters, examples, exploration and evaluation.
    require(0<=index<WORLDS and space in range(9),"rng namespace")
    return np.random.default_rng(np.random.SeedSequence([52820261226,index,space]))


@dataclass(frozen=True)
class Observations:
    values: np.ndarray
    fault: np.ndarray


@dataclass(frozen=True)
class Examples:
    c: np.ndarray
    x: np.ndarray
    y: np.ndarray

    def take(self,sl):
        return Examples(self.c[sl],self.x[sl],self.y[sl])

    @staticmethod
    def join(parts):
        return Examples(*(np.concatenate([getattr(p,k) for p in parts]) for k in ("c","x","y")))


class World:
    def __init__(self,index,order):
        require(order in (2,3),"arity")
        self.index = index
        self.order = order
        g = rng(index,0)
        self.inputs = np.stack([g.permutation(WIDTH)[:3] for _ in range(CONTEXTS)])[:,:order]
        self.perms = np.array([[g.permutation(4) for _ in range(3)] for _ in range(CONTEXTS)])
        self.outputs = np.stack([g.permutation(4) for _ in range(CONTEXTS)])

    def truth(self,c,x):
        require(x.shape==(len(c),WIDTH),"visible rows")
        z = np.zeros(len(c),dtype=int)
        for k in range(self.order):
            channel = self.inputs[c,k]
            z += self.perms[c,k,x[np.arange(len(c)),channel]]
        return self.outputs[c,z % ALPHABET]

    def demonstrations(self):
        x = rng(self.index,1).integers(4,size=(16*8*STAGES,WIDTH))
        c = np.tile([0,2,4],16*8)
        return Examples(c,x,self.truth(c,x))

    def extra(self,balanced):
        g = rng(self.index,2)
        c = np.arange(QUERIES)%6
        if not balanced:
            c = 2*(c%STAGES)
        x = g.integers(4,size=(QUERIES,WIDTH))
        return Examples(c,x,self.truth(c,x))

    def draw(self,training):
        g = rng(self.index,3 if training else 4)
        n = QUERIES if training else TASKS
        return Observations(g.integers(4,size=(n,CONTEXTS,WIDTH)),g.integers(STAGES,size=n))


def rollout(world,bank,policy,faults,query=None):
    """A task visits 3 to 6 contexts on success, at most one recovery per stage."""
    n = len(bank.fault)
    require(bank.values.shape==(n,CONTEXTS,WIDTH),"observation bank")
    alive = np.ones(n,bool)
    paths = np.full((n,CONTEXTS),-1,dtype=int)
    depth = np.zeros(n,dtype=int)
    wrong = 0
    recovery = 0
    for stage in range(STAGES):
        ids = np.flatnonzero(alive)
        for kind in (0,1):
            if not len(ids):
                break
            context = 2*stage+kind
            paths[ids,depth[ids]] = context
            depth[ids] += 1
            visible = bank.values[ids,context].copy()
            pred = policy(context,visible)
            require(pred.shape==(len(ids),) and pred.dtype.kind in "iu" and
                    np.all((pred>=0)&(pred<4)),"action")
            error = pred!=world.truth(np.full(len(ids),context),bank.values[ids,context])
            wrong += int(error.sum())
            if kind:
                recovery += len(ids)
                alive[ids[error]] = False
            else:
                ids = ids[error | (faults & (bank.fault[ids]==stage))]
    result = {"tasks":n,"completed":int(alive.sum()), "steps":int(depth.sum()),
              "recovery":recovery,"incorrect":wrong}
    if query is None:
        return result
    # Emit just one teacher label per episode after termination.
    pick = np.arange(n)
    c = paths[pick,query.integers(depth)]
    require(np.all(c>=0),"unvisited")
    x = bank.values[pick,c]
    return result, Examples(c,x,world.truth(c,x))
