"""Fit from validated demonstrations. Evaluation labels are never passed to a readout."""
from dataclasses import dataclass
import numpy as np

from massive_data import KEYS,N,TOTAL
from massive_panel import digest,require

BASES = ("m","sqm")
MODES = ("raw","center")
PEERS = (1,2,4,8)
SOURCES = (1,2,4)
ALL = (15,7)
RULES = ("ridge","separate","bp")
PRIMARY = ("center","m",15,7,"ridge")


@dataclass(frozen=True)
class Demos:
    actions:np.ndarray
    supporters:np.ndarray
    peers:np.ndarray

    def admit(self,peers,sources):
        require(type(peers) is int and 1<=peers<=15 and
                type(sources) is int and 1<=sources<=7,"mask")
        rows = np.flatnonzero(((self.supporters&sources)!=0)&((self.peers&peers)!=0))
        y = self.actions[rows]
        require((y>=0).all() and (y<60).all(),"unverified")
        return rows,y


def judged(proposals,labels,peer):
    require(proposals.shape==(N,3) and peer.shape==labels.shape==(N,),"panel dimension")
    require(((0<=peer)&(peer<4)).all() and ((0<=labels)&(labels<60)).all(),"codes")
    require(((0<=proposals)&(proposals<60)).all(),"proposals")
    # The same offered action can have multiple witnesses. A wrong route cannot contain
    # the right answer because the menu sets partition the action space.
    hits = proposals==labels[:,None]
    bits = hits@np.array(SOURCES)
    action = np.where(bits!=0,proposals[np.arange(N),hits.argmax(axis=1)],-1)
    return Demos(action,bits,1<<peer)


def demonstrations(task,bank):
    out = {}
    for j,mode in enumerate(MODES):
        pred = np.stack([bank[k].choices[:N,j] for k in KEYS],axis=1)
        out[mode] = judged(pred,task.action[:N],task.peer[:N])
    out["oracle"] = Demos(task.action[:N].copy(),np.full(N,7),1<<task.peer[:N])
    return out


def features(bank,base):
    require(base in BASES,"representation")
    block = np.column_stack([bank[k].features for k in base]).astype(np.float64)
    return np.column_stack([block/(31*np.sqrt(len(base))),np.ones(len(block))])


def moments(z,labels,columns):
    require(z.ndim==2 and len(labels)==len(z),"fit")
    truth = np.eye(columns)[labels]
    return z.T@z,z.T@truth


def linear(z,labels,columns):
    a,b = moments(z,labels,columns)
    return np.linalg.solve(a+4*np.eye(len(a)),b)


def gradient(z,y):
    rng = np.random.Generator(np.random.PCG64(9300))
    d = z.shape[1]
    weights = [rng.normal(size=(d,32))/np.sqrt(d),rng.normal(size=(32,60))/np.sqrt(32),np.zeros(60)]
    m = [np.zeros_like(v) for v in weights]
    v = [np.zeros_like(x) for x in weights]
    labels = np.eye(60)[y]
    require(len(y)>0,"empty Adam")
    for step in range(1,81):
        a,b,c = weights
        h = np.tanh(z@a)
        logits = h@b+c
        p = np.exp(logits-logits.max(axis=1,keepdims=True))
        delta = (p/p.sum(axis=1,keepdims=True)-labels)/len(labels)
        hidden = (delta@b.T)*(1-h*h)
        gradients = (z.T@hidden,h.T@delta,delta.sum(axis=0))
        for i,g in enumerate(gradients):
            m[i] = .9*m[i]+.1*g
            v[i] = .999*v[i]+.001*g*g
            weights[i] -= .02*(m[i]/(1-.9**step))/(np.sqrt(v[i]/(1-.999**step))+1e-8)
    return weights


def rank(matrix):
    require(matrix.ndim==2 and np.isfinite(matrix).all(),"finite scores")
    return matrix-1e-10*np.arange(matrix.shape[1])[None,:]


def respond(scores,owner,domains=None):
    z = rank(scores)
    service = owner[z.argmax(axis=1)] if domains is None else rank(domains).argmax(axis=1)
    prediction = np.where(service[:,None]==owner[None,:],z,-np.inf).argmax(axis=1)
    require(np.array_equal(service,owner[prediction]),"illegal response")
    return prediction


def train(x,fit,y,method,owner):
    require(method in RULES and x.ndim==2 and len(x)>=N and fit.ndim==1 and
            len(y)==len(fit) and len(set(fit))==len(y) and
            ((0<=fit)&(fit<N)).all() and ((y>=0)&(y<60)).all(),"training rows")
    z = x[fit]
    if method=="bp":
        a,b,c = gradient(z,y)
        return (a,b,c),None
    domain = linear(z,owner[y],18) if method=="separate" else None
    return (linear(z,y,60),),domain


def infer(model,x,owner):
    weights,domain = model
    if len(weights)==1:
        values = x@weights[0]
    else:
        a,b,c = weights
        values = np.tanh(x@a)@b+c
    return respond(values,owner,None if domain is None else x@domain)


def name(condition):
    return "_".join(map(str,condition))


def configs(full=True):
    for mode in (*MODES,"oracle"):
        for base in BASES:
            for peer in range(1,16):
                for source in ([7] if mode=="oracle" else range(1,8)):
                    direct = (peer,source)==ALL
                    control = peer==15 and source in SOURCES or peer in PEERS and source==7
                    if not (direct or (mode!="oracle" and (full or control))):
                        continue
                    for rule in (RULES if direct or control else RULES[:1]):
                        yield mode,base,peer,source,rule


def candidates(task,bank,full=True):
    demos = demonstrations(task,bank)
    spaces = {base:features(bank,base) for base in BASES}
    for config in configs(full):
        mode,base,peer,source,rule = config
        x = spaces[base]
        fit,y = demos[mode].admit(peer,source)
        if len(y)==0:
            yield name(config),0,None
            continue
        model = train(x,fit,y,rule,task.owner)
        yield name(config),len(fit),infer(model,x,task.owner)
