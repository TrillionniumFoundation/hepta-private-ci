"""A sparse override table. Attribute selection is the default even on a novel code."""
from fractions import Fraction as F
from hashlib import sha256
from struct import Struct

import numpy as np

TYPES=("flags","agree","partition","ordered","matrix")
WIDTH=(1,2,4,4,595)
METHODS=("safe","strict","common")
HEADER=Struct("<4sBBI")


def check(value):
    if not value:
        raise ValueError("invalid supplement")


def signature(x):
    return int(x[0,16]>0)+2*int(x[0,3]!=0)


def attribute(x):
    pts=x[:3,[20,40,45,60]]@np.array([8,4,2,1],np.int64)
    win=tuple(i for i,v in enumerate(pts) if v==max(pts))
    return ((0,),(1,),(2,),(0,1),(0,2),(1,2),(0,1,2)).index(win if x[0,3] else win[:1])


def keys(x,choices):
    # First element is the default rule. The rest represent paths 0 through 7.
    check(len(choices)==9 and min(choices)>=0 and max(choices)<7)
    c=signature(x)
    match=sum(1<<j for j,v in enumerate(choices[1:]) if v==choices[0])
    labels={}
    orbit=exact=c
    for a in choices:
        orbit=8*orbit+labels.setdefault(a,len(labels))
        exact=8*exact+a
    return (bytes([c]),bytes([c,match]),orbit.to_bytes(4,"little"),
            exact.to_bytes(4,"little"),x.astype("u1").tobytes())


def select(hits,total,rule):
    # hits[e,k] includes the mass of the observation, not the conditional hit rate.
    check(rule in METHODS)
    score=hits[:,1:]-hits[:,0,None]
    if rule=="common":
        gains=score.sum(axis=0)
        return 0 if max(gains)<=0 else 1+int(np.argmax(gains))
    admissible=(score>=0).all(axis=0)&(score>0).any(axis=0)
    if rule=="safe":
        return max([0,*[j+1 for j in range(8) if admissible[j]]],
                   key=lambda i:int(score[:,i-1].sum()) if i else 0)
    best=(F(0),0,0)
    for j in range(8):
        if not admissible[j]:
            continue
        worst=min(F(int(x),int(n)) for x,n in zip(score[:,j],total,strict=True) if n)
        if worst>0:
            best=max(best,(worst,int(score[:,j].sum()),-j-1))
    return -best[-1]


def serialize(kind,method,actions):
    w=WIDTH[kind]
    check(0<=kind<5 and len(actions)<2**32 and method in METHODS)
    parts=[HEADER.pack(b"AG01",kind,METHODS.index(method),len(actions))]
    for key,choice in sorted(actions.items()):
        check(len(key)==w and 1<=choice<=8)
        parts.extend((key,bytes([choice])))
    return b"".join(parts)


def unpack(packet,kind,method):
    magic,source,rule,n=HEADER.unpack_from(packet)
    check(magic==b"AG01" and source==kind and rule==METHODS.index(method))
    width=WIDTH[kind]
    check(len(packet)==HEADER.size+n*(width+1))
    decisions={}
    prev=b""
    for i in range(HEADER.size,len(packet),width+1):
        word=packet[i:i+width]
        branch=packet[i+width]
        check(1<=branch<=8 and word>prev)
        prev=word
        decisions[word]=branch
    return decisions


def compiled(heads):
    check(heads.shape==(4,85) and abs(heads).max()<=8<<24)
    return np.array([heads[0],*[sum(heads[j+1] for j in range(3) if (k>>j)&1)
                                for k in range(1,8)]],np.int64)


def grouped(index,choices,mass):
    # Rows represent distinct matrices. Columns are the four possible service conditions.
    state={}
    slot=[]
    for k in index:
        slot.append(state.setdefault(k,len(state)))
    position=np.array(slot)
    count=len(state)
    totals=np.zeros((count,4),np.int64)
    hits=np.zeros((count,4,9),np.int64)
    visits=mass.sum(axis=2)
    np.add.at(totals,position,visits)
    success=mass[np.arange(len(mass))[:,None,None],np.arange(4)[None,:,None],choices[:,None,:]]
    np.add.at(hits,position,success)
    return state,position,totals,hits,visits,success


def describe(index,choices,mass,kind):
    state,_,totals,hits,visits,success=grouped(index,choices,mass)
    oracle=hits.max(axis=2).sum(axis=0)
    default=hits[:,:,0].sum(axis=0)
    check((default<=oracle).all())
    study={}
    packets={}
    for method in METHODS:
        decision={}
        floor=F(1)
        floor_witness=None
        for key,k in state.items():
            picked=select(hits[k],totals[k],method)
            if picked:
                decision[key]=picked
                diff=hits[k,:,picked]-hits[k,:,0]
                low=min(F(int(x),int(n)) for x,n in zip(diff,totals[k],strict=True) if n)
                if low<=floor:
                    floor=low
                    floor_witness=sha256(key).hexdigest()
        packet=serialize(kind,method,decision)
        loaded=unpack(packet,kind,method)
        check(loaded==decision)
        pick=np.array([loaded.get(k,0) for k in index])
        actual=success[np.arange(len(index)),:,pick]
        received=actual.sum(axis=0)
        realized=received-default
        altered=choices[np.arange(len(index)),pick]!=choices[:,0]
        switches=visits[altered].sum(axis=0)
        lost=int(success[altered,:,0].sum())
        gained=int(actual[altered].sum())
        check(gained-lost==int(realized.sum()))
        if method=="common":
            check(int(received.sum())==int(hits.sum(axis=1).max(axis=1).sum()))
        else:
            check((realized>=0).all() and (not decision or floor>=0))
            if method=="strict":
                check(not decision or floor>0)
        check((received<=oracle).all())
        study[method]=dict(gain=realized.tolist(),switch=switches.tolist(),
            minimum=str(floor) if decision else None,witness=floor_witness,
            changed_codes=len(decision),bytes=len(packet),digest=sha256(packet).hexdigest(),
            lost_mass=lost,gained_mass=gained)
        packets[method]=packet
    check(sum(study["safe"]["gain"])<=sum(study["common"]["gain"]))
    check(sum(study["strict"]["gain"])<=sum(study["safe"]["gain"]))
    return dict(codes=len(state),fully_labeled=(oracle-default).tolist(),methods=study),packets
