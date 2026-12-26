"""Outward risk certificate for decoded Q16 summaries and installed FP32 parameters."""
from fractions import Fraction as F
from struct import Struct

import numpy as np

from ..direct_few.wire import affine
from ..direct_shards.wire import body,frame
from ..model import check


LEVELS = 65535
UNIT = F(1,2*LEVELS)
REPLIES = Struct("<4H")
PAIR = Struct("<ff")
UP,DOWN,ACK = range(154,157)
# Includes binary64 conversion of the rational fallback prevalence.
ALLOWANCE = (UNIT+F(1,2**25)+F(1,2**52))**2
FLOAT_GUARD = F(1,2**50)


def moments(p,y,ids):
    # Exact within-task totals. All binary64 denominators divide the largest one.
    groups = np.unique(ids)
    check(len(groups)>0 and len(p)==len(y)==len(ids),"events")
    check(np.isfinite(p).all() and np.all((0<=p)&(p<=1)) and np.isin(y,(0.,1.)).all(),"unit interval")
    totals = [F(0)]*4
    for i in groups:
        mask = ids==i
        labels = y[mask].astype(int).tolist()
        binary = [float(v).as_integer_ratio() for v in p[mask]]
        scale = max(t[1] for t in binary)
        values = [a*(scale//b) for a,b in binary]
        n = len(labels)
        totals[0] += F(sum(labels),n)
        totals[1] += F(sum(values),n*scale)
        totals[2] += F(sum(x*x for x in values),n*scale*scale)
        totals[3] += F(sum(x*z for x,z in zip(values,labels,strict=True)),n*scale)
    return [v/len(groups) for v in totals]


def encode(values):
    check(len(values)==4 and all(isinstance(v,F) and 0<=v<=1 for v in values),"moments")
    return REPLIES.pack(*(round(v*LEVELS) for v in values))


def decode(raw):
    check(len(raw)==REPLIES.size,"length")
    center = [F(v,LEVELS) for v in REPLIES.unpack(raw)]
    return center,[max(0,v-UNIT) for v in center],[min(1,v+UNIT) for v in center]


def aggregate(items):
    n = sum(k for k,_ in items)
    return [sum(k*v[j] for k,v in items)/F(n) for j in range(4)]


def upper(coeff,lo,hi):
    b,s = map(F,coeff)
    check(-1<=b<=1 and 0<=s<=1,"coefficient")
    a = max((b-lo[0])**2,(b-hi[0])**2)
    if s==0:
        return a
    return a+max(2*b*s*lo[1],2*b*s*hi[1])+s*s*hi[2]-2*s*lo[3]+FLOAT_GUARD


def choose(center,lo,hi):
    # Independent rounding can turn a zero variance negative.
    v = np.asarray(center,dtype=float)
    raw = (v[0],0.) if v[2]<=v[1]*v[1] else affine(v)
    candidate = PAIR.unpack(PAIR.pack(*raw))
    high = upper(candidate,lo,hi)
    take = high<0
    params = candidate if take else PAIR.unpack(PAIR.pack(float(center[0]),0.))
    bound = upper(params,lo,hi)
    check(bound<=ALLOWANCE,"fallback budget")
    return params,take,bound,candidate,high


def probabilities(p,coeff):
    b,s = coeff
    return np.clip(b+s*p,0.,1.)


def fit(blocks,w):
    records,centers,low,high = [],[],[],[]
    upload = 0
    for i,(x,y,ids) in enumerate(blocks):
        p = np.clip(np.c_[np.ones(len(x)),x]@w,0.,1.)
        n = len(np.unique(ids))
        m = moments(p,y,ids)
        if i:
            msg = frame(UP,i,n,encode(m),bits=16,seq=1)
            c,a,b = decode(body(msg,UP,i,n,bits=16,seq=1))
            upload += len(msg)
        else:
            c,a,b = m,m,m
        centers.append((n,c))
        low.append((n,a))
        high.append((n,b))
        records.append((n,m,p,y,ids))
    center,lo,hi = map(aggregate,(centers,low,high))
    params,take,bound,candidate,limit = choose(center,lo,hi)
    down = confirm = 0
    for i in range(1,8):
        sent = frame(DOWN,i,1,PAIR.pack(*params),bits=32,seq=1)
        actual = PAIR.unpack(body(sent,DOWN,i,1,bits=32,seq=1))
        check(params==actual,"installation")
        down += len(sent)
        echo = frame(ACK,i,1,bytes([DOWN]),seq=1)
        check(body(echo,ACK,i,1,seq=1)==bytes([DOWN]),"receipt")
        confirm += len(echo)
    return params,dict(upload=upload,returned=down,ack=confirm),(lo,hi,take,bound,candidate,limit,records)


def audit(params,proof):
    lo,hi,take,bound,candidate,limit,records = proof
    true = aggregate([(n,m) for n,m,*_ in records])
    check(all(a<=v<=b for a,b,v in zip(lo,hi,true,strict=True)),"moments covered")
    def change(coeff):
        values = aggregate([(n,moments(probabilities(p,coeff),y,ids)) for n,m,p,y,ids in records])
        return values[2]-2*values[3]+values[0]**2
    proposal = change(candidate)
    installed = proposal if take else change(params)
    check(proposal<=limit and installed<=bound<=ALLOWANCE,"realized loss")
    check(take==(limit<0) and (take or params[1]==0.),"admission")
    return dict(accepted=take,upper=float(limit),proposal=float(proposal),
                installed=float(installed),bound=float(bound),slope=params[1],intercept=params[0])
