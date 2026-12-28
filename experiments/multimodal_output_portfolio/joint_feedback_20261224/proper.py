"""Finite-horizon entropy-regularized Bellman score, with charged information sets."""
import math
import torch
from soft_control import STOP,BELONG,KEYS,TERMINAL,legal,buy,child
from window_control import require


def penalty(prob,beta,reference=None):
    logp=prob.log()
    logref=-math.log(prob.size(-1)) if reference is None else reference.log()
    return (prob*(logp-logref)).sum(-1)/beta


def respond(loss,beta,regular):
    lp=(-beta*loss).log_softmax(-1)
    prob=lp.exp()
    if regular:
        value=(math.log(loss.size(-1))-torch.logsumexp(-beta*loss,-1))/beta
    else:
        value=(prob*loss).sum(-1)
    return prob,value


def policy(p,regular,beta=24.):
    """Minimize expected exponential loss plus local relative entropies if regular."""
    require(p.dtype==torch.double and p.ndim==3 and p.shape[1:]==(16,16) and
            bool((p>=0).all() and (p.sum((1,2))-1).abs().max()<1e-11),"law")
    require(0<beta<=100,"temperature range")
    local=BELONG@p
    mass=local.sum(-1)
    denom=torch.where(mass>0,mass,1.)
    # Uniform terminal response on an impossible history. No division by zero.
    answer,stop=respond((local@TERMINAL)/denom[:,:,None],beta,regular)
    stop=stop*STOP
    costs={}
    actions={}
    for h,(m,s) in reversed(list(enumerate(KEYS))):
        if m.bit_count()==2:
            costs[h]=stop[:,h]
            continue
        options=[stop[:,h]]
        for j in legal(m)[1:]:
            a,b=child(m,s,j,0),child(m,s,j,1)
            v=(mass[:,a]*costs[a]+mass[:,b]*costs[b])/denom[:,h]
            options.append(buy(m,j)*v)
        actions[h],costs[h]=respond(torch.stack(options,-1),beta,regular)
    return answer,actions,math.exp(32/256)*costs[0]


def score(planned,events,regular,beta=24.,reference=None):
    """Actual moment or, with a reference, the occupation-weighted policy divergence."""
    answer,actions,_=planned
    local=BELONG@events
    mass=local.sum(-1)
    if reference is None:
        stop=((local@TERMINAL)*answer).sum(-1)
    else:
        require(regular,"relative entropy")
        stop=torch.zeros_like(mass)
    if regular:
        r=None if reference is None else reference[0]
        stop=stop+mass*penalty(answer,beta,r)
    stop=stop*STOP
    costs={}
    for h,(m,s) in reversed(list(enumerate(KEYS))):
        if m.bit_count()==2:
            costs[h]=stop[:,h]
            continue
        options=[stop[:,h]]
        for j in legal(m)[1:]:
            a,b=child(m,s,j,0),child(m,s,j,1)
            options.append(buy(m,j)*(costs[a]+costs[b]))
        costs[h]=(actions[h]*torch.stack(options,-1)).sum(-1)
        if regular:
            r=None if reference is None else reference[1][h]
            costs[h]=costs[h]+mass[:,h]*penalty(actions[h],beta,r)
    return math.exp(32/256)*costs[0]


def objective(z,events,regular_plan,regular_score):
    lp=z.double().log_softmax(-1).reshape(-1,16,16)
    nll=-(events*lp).sum()
    planned=policy(lp.exp(),regular_plan)
    loss=score(planned,events,regular_score).sum()
    return loss.log()+.01*nll,nll
