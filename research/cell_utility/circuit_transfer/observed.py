"""One selected edge per endpoint and state. A learner sees just the selected counters."""
import numpy as np

import adapt_graph as base

G = np.array(base.G,dtype=np.int64)
MATCH = (G[:,None,:]==G[None,:,:]).astype(float)
NAMES = ("history","zero","half","small","whole")
SEED = int("dd5414832129ea82",16)
EPS = 0.25


def require(v):
    if not v:
        raise ValueError("invalid selected-edge record")


def project(values):
    ordered = np.sort(values,axis=-1)[...,::-1]
    tau = ((ordered.cumsum(axis=-1)-1)/np.arange(1,10)).max(axis=-1,keepdims=True)
    x = np.maximum(0.,values-tau)
    p = (1-EPS)*x+EPS/9
    require((p>=EPS/9).all() and np.allclose(p.sum(-1),1,atol=1e-11,rtol=0))
    return p/p.sum(axis=-1,keepdims=True)


def observed(selected,exposure):
    """Pack four senders as [replicate, sender, state, hit or exposure]."""
    require(selected.dtype.kind in "iu" and exposure.dtype.kind in "iu"
            and exposure.shape==(4,4) and selected.shape==(4,selected.shape[1],4))
    require((exposure>=0).all() and (exposure<=255).all()
            and (exposure.sum(0)>0).all() and (exposure.sum(0)<=255).all()
            and (selected>=0).all() and (selected<=exposure[:,None,:]).all())
    wire = np.empty((selected.shape[1],4,4,2),np.uint8)
    wire[:,:,:,0] = selected.transpose(1,2,0)
    wire[:,:,:,1] = exposure.T
    return wire.tobytes()


def decode(wire,n):
    require(type(wire) is bytes and len(wire)==n*32)
    a = np.frombuffer(wire,np.uint8).reshape(n,4,4,2)
    ok,count = a.transpose(3,2,0,1).astype(np.int64)
    sizes = count.sum(0)
    require((ok<=count).all() and (sizes>0).all() and (sizes<=255).all())
    return ok,count,sizes


def estimate(prob,which,adv,whole):
    if whole:
        chosen = np.take_along_axis(prob,which[...,None],axis=-1)
        return (which[...,None]==np.arange(9))*(adv.mean(-1,keepdims=True)/chosen)
    uses = MATCH[which]
    inclusion = np.einsum("...k,...ki->...i",prob,uses)
    require((inclusion>=EPS/3-1e-11).all() and (inclusion<=1+1e-11).all())
    return np.einsum("...ki,...i->...k",uses,adv/inclusion)*0.25


class Selected:
    def __init__(self,method,n):
        require(method in NAMES and type(n) is int and n>0)
        self.method = method
        self.rate = 1 if method=="small" else 4
        self.n = n
        self.scores = np.zeros((4,n,9))
        self.correct = np.zeros((4,n,4),np.int64)
        self.count = np.zeros_like(self.correct)
        self.round = 0
        self.pending = None
        self.norm = np.zeros(n)
        self.full = np.zeros(n)

    def choose(self,ticket):
        require(self.pending is None and ticket.shape==(4,self.n) and self.round<64
                and (ticket>=0).all() and (ticket<1).all())
        p = project(self.rate*self.scores)
        cumulative = p.cumsum(-1)
        cumulative[...,-1] = 1.
        selected = (cumulative<=ticket[...,None]).sum(-1)
        self.pending = p,selected.copy()
        return selected

    def learn(self,step,wire):
        require(self.pending is not None and type(step) is int and step==self.round)
        hits,counts,total = decode(wire,self.n)
        p,j = self.pending
        if self.method=="zero":
            prior = 0.
        elif self.method=="half":
            prior = .5
        else:
            prior = (1+self.correct)/(2+self.count)
        residual = (hits-prior*counts)/total
        raw = estimate(p,j,residual,self.method=="whole")
        z = raw-raw.mean(axis=-1,keepdims=True)
        self.scores += z
        self.norm += np.einsum("srj,srj->r",z,z)
        self.correct += hits
        self.count += counts
        self.full += ((hits.sum(0)==total).sum(1))
        self.round += 1
        self.pending = None
        return (hits.sum(0)/total).mean(1)
