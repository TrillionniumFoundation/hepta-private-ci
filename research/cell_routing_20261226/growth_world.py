"""Generated controls for distinguishing observed support from an intervention assumption."""
from itertools import combinations

import numpy as np

from prefix import require
from workflow_world import Observations, TASKS

CASES = 16


def stream(j,context,space):
    return np.random.default_rng(np.random.SeedSequence([72120261226,j,context,space]))


class Laboratory:
    def __init__(self,j,changed):
        require(0<=j<CASES and type(changed) is bool,"case")
        self.j = j
        self.changed = changed
        g = stream(j,19,0)
        self.arity = g.permutation([2,2,2,3,3,3])
        self.locations = np.stack([g.permutation(8)[:3] for _ in range(6)])
        self.transforms = np.stack([[g.permutation(4) for _ in range(3)] for _ in range(6)])
        self.out = np.stack([g.permutation(4) for _ in range(6)])

    def truth(self,ctx,x):
        coords = x[np.arange(len(x))[:,None],self.locations[ctx]]
        add = self.transforms[ctx[:,None],np.arange(3)[None,:],coords]
        triple = self.arity[ctx]==3
        z = add[:,0]+add[:,1]+add[:,2]*triple
        label = self.out[ctx,z%4]
        return (label+(self.changed & triple & (coords!=0).all(axis=1)))%4

    def response(self,c):
        def submit(x):
            require(x.shape==(len(x),8) and x.dtype.kind in "iu" and
                    ((x>=0)&(x<4)).all(),"response")
            return self.truth(np.full(len(x),c),x)
        return submit

    def fresh(self):
        g = stream(self.j,20,2)
        return Observations(g.integers(4,size=(TASKS,6,8)),g.integers(3,size=TASKS))


def passive(j,c,respond):
    x = stream(j,c,1).integers(4,size=(96,8))
    return x,respond(x)


def active(respond):
    # Inspect all eight coordinates. No support or arity is given to this function.
    basis = np.zeros((25,8),int)
    basis[1+np.arange(24),np.arange(24)//3] = np.tile([1,2,3],8)
    first = respond(basis)
    ids = np.flatnonzero((first[1:].reshape(8,3)!=first[0]).any(axis=1))
    require(len(ids) in (2,3),"activation unsupported")
    pairs = [(ids[0],k) for k in ids[1:]]
    if len(pairs)==1:
        pairs.append(next(p for p in combinations(range(8),2) if p not in pairs))
    more = np.zeros((18,8),int)
    for j,(a,b) in enumerate(pairs):
        more[9*j:9*(j+1),a] = np.repeat([1,2,3],3)
        more[9*j:9*(j+1),b] = np.tile([1,2,3],3)
    x = np.vstack((basis,more))
    require((np.count_nonzero(x,axis=1)<=2).all() and len(np.unique(x,axis=0))==43,
            "intervention scope")
    return x,np.concatenate((first,respond(more)))
