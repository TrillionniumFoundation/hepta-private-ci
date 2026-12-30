"""Delayed four-expert editor. Only relative loss counters change. No sensor data or rewards stored as weights."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
import math

NAMES=("00","10","01","11")
ROUTES=("truth","pseudo","none","shuffle","accepted","audit")
ETA=math.log(2)/9
ZERO=(0,0,0,0)


def check(x):
    if not x:
        raise ValueError("invalid event, feedback binding or editor state")


def digest(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def loss(a,y):
    return 9*a*(1-y)+(1-a)*y


def votes(code):
    check(type(code)==int and 0<=code<16)
    return tuple(code>>i&1 for i in range(4))


def weights(state):
    low=min(state)
    v=[math.exp(-ETA*(s-low)) for s in state]
    norm=math.fsum(v)
    return tuple(x/norm for x in v)


@lru_cache(None)
def root(bits):
    # Integer floor of 2^(1/9) * 2^bits.
    low=1<<bits
    high=2*low
    target=1<<(1+bits*9)
    while high-low>1:
        mid=(low+high)//2
        if mid**9 < target:
            low=mid
        else:
            high=mid
    return low


@lru_cache(None)
def decide(state,code):
    # Exact sign of sum (2a-1)*2^(-s/9), with equality resolved as acceptance.
    coeff=[0]*9
    for c,a in zip(state,votes(code),strict=True):
        k,r=divmod(max(state)-c,9)
        coeff[r]+=(2*a-1)*(1<<k)
    if not any(coeff):
        return 1
    precision=16
    while True:
        lo=root(precision)
        lower=upper=0
        for r,k in enumerate(coeff):
            scale=k << ((8-r)*precision)
            lower+=scale*(lo+(k<0))**r
            upper+=scale*(lo+(k>0))**r
        if lower>0:
            return 1
        if upper<0:
            return 0
        precision*=2


@dataclass(frozen=True)
class Ticket:
    step:int
    state:tuple
    patterns:tuple
    hard:tuple

    @property
    def key(self):
        return digest([self.step,self.state,self.patterns,self.hard])


@dataclass(frozen=True)
class Receipt:
    origin:int
    key:str
    due:int
    rows:tuple  # (position, common success bit, inverse observation probability)


def relative(ticket,receipt):
    check(receipt.origin==ticket.step and receipt.key==ticket.key and receipt.due==ticket.step+2)
    sums=[0,0,0,0]
    seen=set()
    for j,y,mult in receipt.rows:
        check(all(type(t)==int for t in (j,y,mult)) and 0<=j<10 and y in (0,1)
              and mult in (1,4) and j not in seen)
        seen.add(j)
        marked=votes(ticket.patterns[j])
        for i,flag in enumerate(marked):
            sums[i]+=mult*(loss(flag,y)-loss(marked[0],y))
    return tuple(sums)


class Editor:
    def __init__(self):
        self.state=ZERO
        self.pending={}
        self.issued=0
        self.journal=[]

    def issue(self,step,patterns):
        check(type(step)==int and step==self.issued and len(patterns)==10
              and step not in self.pending and all(k+2>step for k in self.pending))
        record=Ticket(step,self.state,tuple(patterns),tuple(decide(self.state,a) for a in patterns))
        self.pending[step]=record
        self.issued+=1
        return record

    def apply(self,clock,receipt):
        check(type(clock)==int and clock==receipt.due and receipt.origin in self.pending
              and receipt.origin==min(self.pending) and receipt.origin==len(self.journal))
        t=self.pending[receipt.origin]
        delta=relative(t,receipt)
        check(delta==relative(t,Receipt(receipt.origin,receipt.key,receipt.due,receipt.rows[::-1])))
        check(self.state==(self.journal[-1][2] if self.journal else ZERO))
        after=tuple(x+y for x,y in zip(self.state,delta,strict=True))
        check(after[0]==0 and all(abs(c)<=36*10*(receipt.origin+1) for c in after))
        self.journal.append((self.state,delta,after,t.key))
        self.state=after
        del self.pending[receipt.origin]

    def rollback(self):
        check(not self.pending and self.journal)
        before,delta,after,_=self.journal[-1]
        check(after==self.state and tuple(x-d for x,d in zip(after,delta,strict=True))==before)
        self.state=before
        self.journal.pop()

    def close(self):
        check(not self.pending and self.issued==len(self.journal))
        old=list(self.journal)
        tail=self.state
        while self.journal:
            self.rollback()
        check(self.state==ZERO)
        # Read-only reconstruction. The active editor remains at its initial weights.
        state=ZERO
        for prev,delta,after,_ in old:
            check(state==prev)
            state=tuple(c+d for c,d in zip(state,delta,strict=True))
            check(state==after)
        check(state==tail)
        self.issued=0
        return dict(commits=len(old),nonzero_updates=sum(d!=ZERO for _,d,_,_ in old),
                    final_state=tail,final_weights=weights(tail),journal_digest=digest(old),
                    rolled_back=self.state,replayed_state=state)
