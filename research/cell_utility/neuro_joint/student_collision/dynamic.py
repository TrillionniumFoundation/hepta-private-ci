"""Exact finite decision problem with a restricted view and possibly absent goals."""
from fractions import Fraction as F
from functools import cache
from itertools import product

import numpy as np

from prefix import root
from ..student_dialogue import control as c

INFO=("base","lexical")
HORIZONS=(0,1,2)


@cache
def tree(counts,ch,left):
    """Each tuple holds (intent, required action, mass). All weights are positive."""
    c.check(counts and 0<=left<=2)
    total=sum(n for _,_,n in counts)
    options=(c.ABSTAIN,*sorted({label for _,label,_ in counts}))
    best=None
    for a in options:
        value=sum(c.utility(a,y)*n for _,y,n in counts)/total
        if best is None or value>best.value:
            best=c.Node(value,a)
    if left and best.value<1:
        for mask in c.MASKS:
            posterior=[]
            value=-c.ASK
            for k in range(3):
                terms=tuple((j,y,n*prob) for j,y,n in counts if (prob:=c.reply(ch,j,mask)[k]))
                mass=sum(n for _,_,n in terms)
                if k==2 or not terms:
                    sub=c.Node(-F(1,10))
                else:
                    sub=tree(tuple((j,y,n/mass) for j,y,n in terms),ch,left-1)
                posterior.append(sub)
                value+=mass*sub.value/total
            if value>best.value:
                best=c.Node(value,mask=mask,children=tuple(posterior))
    return best


def unique_rows(data):
    idx=np.argwhere(data>0)
    c.check(len(idx)>0 and len(set(int(i) for i,_ in idx))==len(idx))
    total=int(data.sum())
    return tuple((int(i),int(j),F(int(data[i,j]),total)) for i,j in idx)


def learn(data):
    bank={}
    for state,visible in product(range(4),repeat=2):
        group=data[state,visible]
        for bit in (None,0,1):
            table=group.sum(axis=0) if bit is None else group[bit]
            if not table.any():
                continue
            rows=unique_rows(table)
            for channel,horizon in product(c.CHANNELS,HORIZONS):
                key=(state,visible,bit,channel,horizon)
                bank[key]=tree(rows,channel,horizon)
    return bank


def digest(bank):
    return root([[k,v.describe(),str(v.value)] for k,v in bank.items()])


def limit(data,bank,with_bit,ch):
    """Use true evaluation counts for the distribution-aware upper bounds only."""
    weight=int(data.sum())
    correct=0
    min_questions=F(0)
    opt=[F(0)]*3
    for state,visible in product(range(4),repeat=2):
        group=data[state,visible]
        for bit in ((0,1) if with_bit else (None,)):
            dist=group.sum(axis=0) if bit is None else group[bit]
            n=int(dist.sum())
            if not n:
                continue
            labels=dist.sum(axis=0)
            correct+=int(labels.max())
            rows=[(j,int(mass)) for j,mass in enumerate(labels) if mass]
            c.check(len(rows)<=4)
            min_questions+=n*F(c.limits(rows)["mean"])
            for depth in HORIZONS:
                opt[depth]+=n*bank[state,visible,bit,ch,depth].value
    return dict(zero_accuracy=str(F(correct,weight)),mean_queries=str(min_questions/weight),
                optimum=[str(v/weight) for v in opt])
