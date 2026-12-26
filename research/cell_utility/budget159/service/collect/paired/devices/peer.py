"""Synthetic five-host paired learning. All inputs and claims are local study data."""
from fractions import Fraction as F
from math import lcm
from random import Random
import json

Q=F(243934234,277063967)
A=F(293,330)
E=F(1,2000)
D=F(1,250)
C=F(99,100)
# Each entry is p, z, differential shift. The last one is intentionally invalid.
CASES=((A,-D,E),(1-A,-D,-E),(Q,-D,-E),(F(1,2),-D,-E),(Q,D,-2*D))
STOPS=(70,8192,24576,53440)
M=5
ALL=tuple(range(M))
W=((-27366108,3299502,33052644),(370659281,-52673833,-801424404),
   (3337449,-22815276,-49670376),(-63270639,363732556,662012174))
L=10373491182


def check(ok):
    if not ok:
        raise ValueError("invalid schedule or count")


def advance(rows,prior):
    counts=tuple(map(sum,zip(*(r[:3] for r in rows),strict=True)))
    flags=[sum(x*y for x,y in zip(counts,w,strict=True))>=L for w in W]
    return [p or (1 if flags[2*j] else -1 if flags[2*j+1] else 0) for j,p in enumerate(prior)]


def make(seed,epoch,i,j,prior):
    n=STOPS[epoch]
    observed=sum(prior[:3])
    check(observed==(STOPS[epoch-1] if epoch else 0))
    p,z,bias=CASES[j]
    u,v=p+z,C+z+bias
    den=lcm(u.denominator,v.denominator)
    a=int(den*u)
    b=int(den*(1-v))
    rng=Random(bytes.fromhex(seed)+bytes((epoch,i,j)))
    row=list(prior)
    for t in range(observed,n):
        identity=rng.randrange(2)
        w=rng.randrange(den)
        symbol=identity^int(w>=a)
        control=int(w>=b)
        hits=row[3]
        flip=int(2*hits<t) if 2*hits!=t else rng.randrange(2)
        submitted=symbol^flip
        # Only the approved terminal success bit and paired reference outcome are delivered.
        success=int(submitted==identity)
        bit=success^flip
        row[1+bit-control]+=1
        row[3]+=bit
        row[4]+=success
    return row


def validate(r,old,n):
    check(isinstance(r,list) and len(r)==5 and all(type(x) is int for x in r))
    v=[x-y for x,y in zip(r,old,strict=True)]
    length=n-sum(old[:3])
    check(min(v)>=0 and sum(v[:3])==length and v[2]<=v[3]<=length-v[0] and v[4]<=length)


def complete(row):
    return 0 not in row


def replay(seed,history,drop=M):
    check(type(drop) is int and 0<=drop<=M and len(bytes.fromhex(seed))==32)
    check(len(history)<=len(STOPS))
    members=[i for i in ALL if i!=drop]
    masks=[drop] if drop!=M else [*ALL,M]
    state=[[[0,0] for _ in masks] for _ in CASES]
    previous={i:[[0]*5 for _ in CASES] for i in members}
    for t,packets in enumerate(history):
        check(len(packets)==len(members))
        for i,packet in zip(members,packets,strict=True):
            check(packet[:3]==[seed,t,i] and len(packet)==4 and len(packet[3])==len(CASES))
        for j,ss in enumerate(state):
            values=[packet[3][j] for packet in packets]
            if values[0] is None:
                check(all(x is None for x in values) and all(map(complete,ss)))
                continue
            # Reduced replays may receive more already-collected checkpoints after freezing.
            check(drop!=M or not all(map(complete,ss)))
            for i,value in zip(members,values,strict=True):
                validate(value,previous[i][j],STOPS[t])
                previous[i][j]=value
            for k,omit in enumerate(masks):
                retained=[v for i,v in zip(members,values,strict=True) if i!=omit]
                ss[k]=advance(retained,ss[k])
    return state,previous


def decide(state):
    return [[int(a==1)-int(b==1) for a,b in ss] for ss in state]


def act(seed,history,i):
    check(i in ALL)
    state,records=replay(seed,history)
    t=len(history)
    if t==len(STOPS) or all(complete(x) for ss in state for x in ss):
        return dict(choices=decide(state),state=state)
    rows=[None if all(map(complete,ss)) else make(seed,t,i,j,records[i][j])
          for j,ss in enumerate(state)]
    return dict(packet=[seed,t,i,rows],state=state)


def confirm(seed,history,drop,future,i):
    check(drop in ALL and i in ALL and drop!=i and seed!=future and len(bytes.fromhex(future))==32)
    states,records=replay(seed,history,drop)
    check(len(history)==len(STOPS) or all(complete(x) for ss in states for x in ss))
    actions=[row[0] for row in decide(states)]
    decisions=[]
    for j,orientation in enumerate(actions):
        # Invalid calibration is never allowed into even the synthetic consumer.
        eligible=abs(CASES[j][2])<=E
        rng=Random(bytes.fromhex(future)+bytes((i,j)))
        correct=raw=0
        p=CASES[j][0]
        serving=orientation if eligible else 0
        for _ in range(8192):
            truth=rng.randrange(2)
            proposed=truth^int(rng.randrange(p.denominator)>=p.numerator)
            raw+=proposed==truth
            if serving:
                action=proposed^int(serving<0)
                correct+=action==truth
        decisions.append([orientation,serving,8192*abs(serving),correct,raw])
    return dict(without=drop,worker=i,decisions=decisions,retained=len(records))
