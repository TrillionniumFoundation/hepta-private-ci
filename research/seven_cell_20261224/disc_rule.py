"""Typed local rule, paid validation and mutable proposal credits, using Q22 HIA."""
import ctypes
from hashlib import sha256
from itertools import product
from struct import pack

import numpy as np

from disc_data import HERE,check,h,load,js,FINAL

Q=1<<22
PSEUDO=(0,1,2,4,8,16,32,64)
CHOICES=tuple(product(range(8),range(8),range(2)))
INITIAL=(1,4,0)
STOCK=("never","full","constant","threshold")
CREDIT=tuple((Q//2,0) for _ in range(6))


class Update:
    def __init__(self,folder):
        p=(folder/"credit.so").resolve()
        check(h(p.read_bytes())==load(HERE/"hia_build.json")["modules"]["credit"]["shared_sha256"],
              "same HIA binary")
        self.fn=ctypes.CDLL(str(p)).mem_credit_step
        self.fn.restype=ctypes.c_uint64
        self.fn.argtypes=[ctypes.c_uint64]*6
        self.n=0
        self.t=sha256()

    def apply(self,prior,n,total,retain):
        check(0<=prior<=Q and 0<n<=4096 and 0<=total<=n*Q and 0<=retain<=4096,"domain")
        v=self.fn(prior,n,total,0,retain,Q)
        self.n+=1
        self.t.update(pack("<5Q",prior,n,total,retain,v))
        gap=total-prior*n
        denom=n+retain
        step,rem=divmod(abs(gap),denom)
        step+=int(rem*2>denom)
        check(v==prior+(step if gap>0 else -step) and 0<=v<=Q,"step")
        return v

    def report(self):
        return dict(calls=self.n,trace=self.t.hexdigest())


def paths(api,t):
    # Only low-cost features, A and B correctness increments enter the decisions.
    return decisions(api,t.top,t.margin,t.far,t.a,t.b)


def decisions(api,top,margin,far,a,b):
    check(len(a)==96 and len(b)==64 and len(top)==len(margin)==len(far)==256,"task")
    # Score relative to cheap. B, C begin at position 96 and 160.
    validation=16*b-1
    default=int(validation.sum()>0)
    target=max(0,int(validation.sum()))
    thresholds=top[96:][None,:]<=np.arange(8)[:,None]
    best=int(np.argmax(thresholds[:,:64]@validation))
    switch=thresholds[best,64:]
    actions=[np.zeros(FINAL,bool),np.ones(FINAL,bool),np.full(FINAL,bool(default)),switch]
    accepted=[]
    priors=(Q//2,api.apply(Q//2,96,int((a+1).sum())*(Q//2),0))
    for mask in range(8):
        group=(((top if mask&1 else 0)*8+(margin if mask&2 else 0))*2
               + (far.astype(np.int64) if mask&4 else np.zeros_like(top)))
        grid,inverse=np.unique(group,return_inverse=True)
        n=np.bincount(inverse[:96],minlength=len(grid))
        s=np.bincount(inverse[:96],weights=a+1,minlength=len(grid)).astype(int)
        for retain in PSEUDO:
            for prior in priors:
                scores=[api.apply(prior,int(k),int(z)*(Q//2),retain) if k else prior
                        for k,z in zip(n,s,strict=True)]
                purchases=np.array(scores)[inverse[96:]]>17*Q//32
                keep=int(purchases[:64]@validation)>target
                accepted.append(keep)
                actions.append(purchases[64:] if keep else actions[2])
    check(len(actions)==len(STOCK)+len(CHOICES),"grid")
    return np.stack(actions),np.asarray(accepted,dtype=bool)


def proposals(credit):
    order=sorted(range(6),key=lambda op:(-credit[op][0],op))
    pair=order[:2]
    return tuple(sorted(pair+[min(order[2:],key=lambda op:(credit[op][1],op))]))


def edit(rule,op):
    mask,level,prior=rule
    if op<3:
        mask^=1<<op
    elif op<5:
        level=min(7,max(0,level+(1 if op==4 else -1)))
    else:
        check(op==5,"operation")
        prior^=1
    return mask,level,prior


def index(rule):
    return len(STOCK)+CHOICES.index(tuple(rule))


def select(rule,ops,scores):
    candidates=[tuple(rule)]+[edit(rule,k) for k in sorted(ops)]
    return max(candidates,key=lambda v:scores[index(v)])


def generation(api,rule,credit,scores,rows):
    ops=proposals(credit)
    gains=[]
    child=list(credit)
    for op in ops:
        gain=int(scores[index(edit(rule,op))]-scores[index(rule)])
        check(abs(gain)<=17*rows,"gain")
        q=((17*rows+gain)*Q+17*rows)//(34*rows)
        old,n=credit[op]
        child[op]=api.apply(old,1,q,n),n+1
        gains.append(gain)
    next_rule=select(rule,ops,scores)
    return dict(before=rule,prior=credit,ops=ops,gains=gains,rule=next_rule,credit=tuple(child),
                panel=h(js(list(map(int,scores)))),total=len(ops)+1,draws=rows*(len(ops)+1))
