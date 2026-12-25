"""Predictable mixtures with response-level aggregate readout and a one-byte reference."""
import numpy as np
from scipy.special import logsumexp
from ..data import require
from .cluster import K


def experts(q,rank,full):
    # q columns are G and locally trained conditional distributions on identical byte histories.
    global_p = q[:,0]
    local = .75*global_p[:,None]+.25*q[:,1:]
    if full:
        model = np.c_[global_p,local]
        prior = np.full((len(rank),K+1),.25/(K-1))
        prior[:,0] = .5
        prior[np.arange(len(rank)),rank[:,0]+1] = .25
    else:
        model = np.c_[global_p,local[np.arange(len(rank)),rank[:,0]],
                        local[np.arange(len(rank)),rank[:,1]]]
        prior = np.broadcast_to([.5,.375,.125],model.shape)
    return model,prior


def stepwise(p,u):
    """Distribution over the next symbol, followed by a posterior after that symbol."""
    require(np.allclose(p.sum(axis=1),1.) and np.all(p>0),"invalid cell")
    require(np.isclose(u.sum(),1.) and np.all(u>=0),"invalid weights")
    pred = u@p
    return pred,(p.T*u)/pred[:,None]


def logpath(neglog,init,group):
    # Per-answer cost equals difference in the cumulative prefix log normalizer.
    first = np.r_[True,group[1:]!=group[:-1]]
    start = np.flatnonzero(first)
    size = np.diff(np.r_[start,len(group)])
    require(np.array_equal(group,np.repeat(np.arange(len(size)),size)),"group order")
    require(len(init)==len(size) and neglog.shape[1]==init.shape[1] and np.all(init>0)
            and np.allclose(init.sum(axis=1),1),"prior")
    history = np.zeros_like(neglog)
    total = np.add.reduceat(neglog,start,axis=0)
    for j,n in zip(start,size):
        if n>1:
            history[j+1:j+n] = neglog[j:j+n-1].cumsum(axis=0)
    before = np.log(init)[group]-history
    previous = logsumexp(before,axis=1)
    current = logsumexp(before-neglog,axis=1)
    loss = previous-current
    summed = np.add.reduceat(loss,start)
    limit = total-np.log(init)
    exact = -logsumexp(-limit,axis=1)
    require(np.allclose(summed,exact,rtol=0,atol=1e-8) and np.all(summed[:,None]<=limit+1e-8),
            "mixture guarantee")
    return loss,np.exp(before-previous[:,None]),dict(
        max_discrepancy=float(np.abs(summed-exact).max()),
        max_violation=float((summed[:,None]-limit).max()/np.log(2)),
        largest_regret_bits=float((summed-total.min(axis=1)).max()/np.log(2)),
        bits_cap=float(-np.log2(init.min())))


def route(q,index,label,size,rank,full,boundary=False):
    # Gather only true conditional probabilities in this offline scorer.
    # Expert order, prior and all predictions are independent of the target symbol.
    n = len(size)
    start = np.cumsum(size)-size
    total = np.zeros((n,1+K if full else 3))
    for j in range(0,n,512):
        r = slice(j,min(n,j+512))
        s = slice(start[j],start[j]+size[r].sum())
        p,_ = experts(q[index[s]],np.repeat(rank[label[r]],size[r],axis=0),full)
        total[r] = np.add.reduceat(-np.log(p),start[r]-start[j],axis=0)
    _,prior = experts(np.ones((len(rank),K+1)),rank,full)
    losses,weights,guard = logpath(total,prior,label)
    summary = dict(guard=guard,global_weight=float(weights[:,0].mean()),
                   first=int((np.r_[True,label[:-1]!=label[1:]]).sum()))
    alt = None
    if boundary:
        alt = np.empty(n)
        for j in range(0,n,512):
            r = slice(j,min(n,j+512))
            s = slice(start[j],start[j]+size[r].sum())
            p,_ = experts(q[index[s]],np.repeat(rank[label[r]],size[r],axis=0),full)
            u = np.repeat(weights[r],size[r],axis=0)
            alt[r] = np.add.reduceat(-np.log2((p*u).sum(axis=1)),start[r]-start[j])
    return losses/np.log(2),alt,summary,total/np.log(2)
