"""Causal next-byte scoring with at most one extra suffix read after pruning."""
from collections import deque
from dataclasses import dataclass
from math import fsum,log2

import numpy as np
from byte_local import Local
from massive_panel import digest,require
from utf8_content import SETS
from utf8_route_graph import graph
from utf8_route_live import Track,shared
from utf8_route_switch import switch,train
from utf8_split_history import bits
from utf8_suffix import JOINED,discount,events


@dataclass(frozen=True)
class Config:
    every:int
    until:int
    width:int
    minimum:int

    @property
    def plan(self):
        return (4,self.every,self.until,8,32)


MAIN=Config(4,16,16,2)
ALT=Config(8,36,12,1)


def router(seq):
    votes=train(seq)
    require(len(votes)==2619 and digest(sorted(votes.items()))==
            "d8012c6d178bdf63a672a497fe4572490161d33ba6f604fa2221e11091d2ae08","gate")
    return graph([seq[i] for i in JOINED])<=.4,votes


class PrefixVotes:
    def __init__(self,table,cfg):
        self.table=table
        self.q=deque()
        self.prev=256
        self.total=[0]*10
        self.cfg=cfg

    def select(self):
        m=max(self.total)
        return self.total.index(m) if m>=self.cfg.minimum else None

    def observe(self,x):
        vote=self.table.get(self.prev*256+x)
        self.prev=x
        self.q.append(vote)
        if vote is not None:
            self.total[vote]+=1
        if len(self.q)>self.cfg.width:
            old=self.q.popleft()
            if old is not None:
                self.total[old]-=1


@dataclass(frozen=True)
class Loss:
    switched:float
    base:float
    visits:int
    extra:int
    fallback:float


def evaluate(cells,text,router,cfg=MAIN):
    edges,table=router
    require(len(cells)==10 and edges.shape==(10,10),"ten")
    vote=PrefixVotes(table,cfg)
    active=list(range(10))
    stopped={}
    tracks=[Track(cell) for cell in cells]
    mem=Local()
    local_terms=[]
    near_terms=[]
    rescue_terms=[]
    previous=posterior=0.
    visits=extra=0
    for slot,x,keys in events(text):
        # Selection and membership depend on previous events only.
        selected=vote.select()
        s=slot[0]
        local,near,latin=shared(mem,s,x)
        local_terms.append(-log2(local))
        near_terms.append(-log2(near))
        f=bits([fsum(local_terms),fsum(near_terms)])
        costs=[0.]*10
        for j in active:
            t=tracks[j]
            t.emit(slot,x,keys,local,near,latin)
            costs[j]=t.code()
        visits+=len(active)
        for j,offset in stopped.items():
            costs[j]=f+offset
        b=bits(costs)
        predicted=b-previous
        if selected is None:
            special=predicted
        elif selected in stopped:
            cell=cells[selected]
            n,_=cell.head.trained(slot,x)
            special=-log2(discount(cell.params,keys,x,n))
            extra+=1
        else:
            special=tracks[selected].suffix[-1]
        code,posterior=switch(posterior,predicted,special,1/16)
        rescue_terms.append(code)
        previous=b
        k=len(local_terms)
        vote.observe(x)
        mem.learn(SETS[s],x)
        if k<=32 and (k-4)%cfg.every==0 and k>=4:
            best=min(active,key=costs.__getitem__)
            for j in active:
                allow=32 if k<cfg.until and edges[best,j] else 8
                if costs[j]>costs[best]+allow:
                    stopped[j]=costs[j]-f
            active=[j for j in active if j not in stopped]
    require(len(local_terms)>0 and len(active)>0,"stream")
    r=fsum(rescue_terms)
    # Exact 4 : 1 : 3 sequence mixture with a stable log-sum.
    result=bits([b,b,b,b,f,r,r,r])
    require(result<=min(f+2,b+1)+1.e-8 and visits+extra<=10*len(local_terms),"bound")
    return Loss(result,b,visits+extra,extra,f)
