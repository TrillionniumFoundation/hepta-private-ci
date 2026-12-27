"""Causal routing over two visible fields. Only accepted learner examples update the state."""
from itertools import product
import numpy as np

from desk_panel import COLORS,VISIBLE,digest,require
from open_tasks import extract,normalized

WIRING = tuple(product(range(2),repeat=2))
CACHE = np.eye(5,dtype=np.float64)


def design():
    text = sorted({s for obs in VISIBLE[:240] for s in obs[1:]})
    vocab = sorted(set().union(*(extract(s) for s in text)))
    need = set(text)
    novel = sorted({s for obs in VISIBLE[240:] for s in obs[1:]}-need)
    index = {v:i for i,v in enumerate(text+novel)}
    rows = [extract(s) for s in text+novel]
    phrase = normalized([[k in row for k in vocab] for row in rows])
    left = np.array([index[a] for c,a,b in VISIBLE])
    right = np.array([index[b] for c,a,b in VISIBLE])
    side = np.asarray([COLORS.index(c) for c,a,b in VISIBLE])
    route = np.stack([np.where(np.take(rule,side)==0,left,right) for rule in WIRING])
    require(len(text)==30 and np.max(route[:,:240])<len(text),"training phrases")
    both = np.column_stack([phrase[left,:-1],phrase[right,:-1]])
    flags = np.eye(2)[side]
    bias = np.ones(len(side))
    views = dict(blind=np.column_stack([both,bias]),add=np.column_stack([both,flags,bias]),
                 interaction=np.column_stack([both*flags[:,0:1],both*flags[:,1:],bias]))
    return phrase,route,views,dict(words=len(vocab),terms=digest(vocab),train=len(text),test=len(novel))


def pick(y):
    require(y.shape[-1]==5 and np.isfinite(y).all(),"scores")
    return np.argmax(y-np.arange(5)*1e-10,axis=-1)


def collect(accepted):
    count = np.zeros(240,dtype=np.int64)
    reward = np.zeros((240,5),dtype=np.int64)
    for item in accepted:
        if item is not None:
            seq,labels = item
            for j,k in zip(seq,labels,strict=True):
                require(type(j) is type(k) is int and 0<=j<240 and 0<=k<5,"demonstration")
                count[j]+=1
                reward[j,k]+=1
    require(np.all(np.max(reward,axis=1)==count),"contradictory teachers")
    return count,reward


def direct(x,count,reward):
    # Each distinct observation appears once in the solve, preserving multiplicity.
    pos = np.flatnonzero(count)
    if not len(pos):
        return np.zeros((len(x),5))
    a = x[pos]
    v = a@a.T
    v[np.diag_indices(len(pos))] += 4/count[pos]
    y = reward[pos]/count[pos,None]
    return x@a.T@np.linalg.solve(v,y)


def spread(phrase,route,accepted,order):
    require(len(accepted)==768 and sorted(order)==list(range(768)),"permutation")
    f = phrase[:30]
    prior = f@f.T/4
    cov = np.stack([prior.copy() for _ in WIRING])
    score = np.zeros((4,len(f),5))
    errors = np.zeros(4,np.int64)
    log = []
    history = []
    ids = np.arange(4)
    for index in order:
        r = int(np.argmin(errors))
        # Freeze the chosen policy on *all* training observations before receipt access.
        fixed = pick(score[r])[route[r,:240]]
        history.append((index,r,fixed))
        example = accepted[index]
        if example is None:
            log.append([index,r,None])
            continue
        steps,labels = example
        forecast = pick(score)
        guesses = forecast[ids[:,None],route[:,steps]]
        errors += np.sum(guesses!=np.asarray(labels),axis=1)
        log.append([index,r,errors.tolist()])
        for j,y in zip(steps,labels,strict=True):
            pos = route[:,j]
            cross = cov[ids,pos,:].copy()
            gain = cross/(1+cross[ids,pos,None])
            score += gain[:,:,None]*(CACHE[y]-score[ids,pos])[:,None,:]
            cov -= gain[:,:,None]*cross[:,None,:]
    chosen = int(np.argmin(errors))
    count,reward = collect(accepted)
    delta = []
    for i,rule in enumerate(route):
        ref = direct(phrase[rule],count,reward)[:240]
        err = float(np.max(np.abs(score[i,rule[:240]]-ref)))
        require(err<1e-9,"online ridge")
        delta.append(err)
    info = dict(chosen=chosen,ties=int(np.sum(errors==errors.min())),errors=errors.tolist(),
                gap=max(delta),path=digest(log),changes=sum(a[1]!=b[1] for a,b in zip(log,log[1:])))
    return history,info


def bp(x,count,reward):
    # Exact grouping of duplicate rows for full-batch cross entropy.
    pos = np.flatnonzero(count)
    if not len(pos):
        return np.zeros((len(x),5))
    z = x[pos]
    truth = reward[pos]
    rng = np.random.Generator(np.random.PCG64(8700))
    weights = [rng.normal(size=(z.shape[1],32))/np.sqrt(z.shape[1]),
               rng.normal(size=(32,5))/np.sqrt(32),np.zeros(5)]
    m,v = ([np.zeros_like(w) for w in weights] for _ in range(2))
    for t in range(1,81):
        hidden = np.tanh(z@weights[0])
        logits = hidden@weights[1]+weights[2]
        p = np.exp(logits-logits.max(axis=1,keepdims=True))
        derivative = (p/p.sum(axis=1,keepdims=True)*count[pos,None]-truth)/count.sum()
        dx = (derivative@weights[1].T)*(1-hidden**2)
        gradients = [z.T@dx,hidden.T@derivative,derivative.sum(axis=0)]
        for i,g in enumerate(gradients):
            m[i] = 0.9*m[i]+0.1*g
            v[i] = 0.999*v[i]+0.001*g*g
            weights[i] -= 0.02*(m[i]/(1-0.9**t))/(np.sqrt(v[i]/(1-0.999**t))+1e-8)
    return np.tanh(x@weights[0])@weights[1]+weights[2]
