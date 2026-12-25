"""Exact differentiable policy for finite joint laws. No truth in the planner."""
import math

import torch
from window_control import FEE, SETS, GAIN, require

KEYS=tuple((sum(1<<i for i in subset),s) for subset in SETS
           for s in range(16) if not s&~sum(1<<i for i in subset))
INDEX={h:i for i,h in enumerate(KEYS)}
BELONG=torch.tensor([[s&mask==v for s in range(16)] for mask,v in KEYS],dtype=torch.double)
TERMINAL=torch.exp(-torch.tensor(GAIN,dtype=torch.double))
STOP=torch.tensor([math.exp(int(m.bit_count()<2)/256) for m,s in KEYS],dtype=torch.double)


def legal(mask):
    # Action -1 is stop, followed by each unpurchased observation in stream order.
    return (-1,*(i for i in range(4) if not mask&(1<<i)))


def child(mask,s,i,bit):
    return INDEX[mask|(1<<i),s|(bit<<i)]


def buy(mask,i):
    return math.exp((FEE[i]+(8 if not mask else 0))/256)


def plan(p,beta=24.):
    """Return an adapted behavioral policy for all possible information sets."""
    require(p.ndim==3 and p.shape[1:]==(16,16) and p.dtype==torch.double,"law shape")
    require(bool((p>0).all() and (p.sum((1,2))-1).abs().max()<1e-10),"interior joint")
    joint=BELONG@p
    mass=joint.sum(-1)
    expected=(joint@TERMINAL)/mass[:,:,None]
    answer=(-beta*expected).softmax(-1)
    now=(answer*expected).sum(-1)*STOP
    policy={}
    cost={}
    for h,(m,s) in reversed(list(enumerate(KEYS))):
        if m.bit_count()==2:
            cost[h]=now[:,h]
            continue
        values=[now[:,h]]
        for j in legal(m)[1:]:
            a,b=child(m,s,j,0),child(m,s,j,1)
            v=(mass[:,a]*cost[a]+mass[:,b]*cost[b])/mass[:,h]
            values.append(buy(m,j)*v)
        vals=torch.stack(values,-1)
        policy[h]=(-beta*vals).softmax(-1)
        cost[h]=(policy[h]*vals).sum(-1)
    return answer,policy,math.exp(32/256)*cost[0]


def replay(planned,observation,target):
    """Offline integration of every realized paid path, using fixed historical events."""
    answer,policy,_=planned
    require(observation.shape==(len(target),4) and len(answer)==len(target),"event shape")
    require(bool(((observation==0)|(observation==1)).all() and
                 ((target>=0)&(target<16)).all()),"event range")
    now=(answer*TERMINAL[target,None,:]).sum(-1)*STOP
    cost={}
    for h,(m,s) in reversed(list(enumerate(KEYS))):
        if m.bit_count()==2:
            cost[h]=now[:,h]
            continue
        values=[now[:,h]]
        for j in legal(m)[1:]:
            a,b=child(m,s,j,0),child(m,s,j,1)
            values.append(buy(m,j)*torch.where(observation[:,j].bool(),cost[b],cost[a]))
        cost[h]=(policy[h]*torch.stack(values,-1)).sum(-1)
    return math.exp(32/256)*cost[0]


def objectives(logits,obs,target,w):
    truth=obs@torch.tensor([16,32,64,128])+target
    logp=logits.double().log_softmax(-1)
    nll=-(w@logp.gather(1,truth[:,None]).squeeze(1))
    ce=-(w@replay(plan(logp.exp().reshape(-1,16,16)),obs,target)).log()
    return ce,nll
