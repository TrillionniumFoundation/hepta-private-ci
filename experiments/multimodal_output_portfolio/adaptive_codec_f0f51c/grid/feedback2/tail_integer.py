"""Integer upper certificate at S for all five independent prefix probabilities.

The proof concerns the exact binary64 aggregates in the published input table.
No ordering claim about the true worst tail is needed for an upper certificate.
"""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np

import exhaustive


PIN="3097423822f267b5e9f96cf9b06d580be71e40800671671a28a39c76c16a9865"
Q=2**31
SLOTS=((0,1),(2,3),(4,))
M=12**12


def check(b):
    if not b:
        raise ArithmeticError("invalid interval certificate")


def ceildiv(x,n):
    return -((-x)//n)


def scale(a,n):
    x=np.asarray(a,np.float64)
    check(np.isfinite(x).all() and x.shape==(12,4) and np.all(abs(x)<=n))
    return np.floor(np.ldexp(x,31)).astype(np.int64),np.ceil(np.ldexp(x,31)).astype(np.int64)


def checks(data):
    n=np.array(data["counts"],np.int64)
    totals=np.array(data["requests"],np.int64)
    check(n.shape==(12,4) and np.all(n>=0) and np.all(n.sum(1)>0)
          and np.all(n.sum(1)<=totals) and np.all(totals<=512))
    base,change=([scale(y,n) for y in data[key]] for key in ("original","change"))
    # Verify every corner of each affine conditional cell, even under speaker reweighting.
    for i,ids in enumerate(SLOTS):
        lo,hi=base[i]
        lo=lo+sum(np.minimum(0,change[j][0]) for j in ids)
        hi=hi+sum(np.maximum(0,change[j][1]) for j in ids)
        check(np.all(lo>=(-Q//32)*n) and np.all(hi<=(Q//4)*n))
    return n,totals,base,change


def slopes(prepared,m):
    n,totals,base,change=prepared
    check(m.dtype==np.int64 and np.all(m>=0) and np.all(m.sum(1)==12))
    nz=m@n
    N=nz.sum(1)
    B=m@totals
    cols=[]
    for i,ids in enumerate(SLOTS):
        lo=(m@base[i][0])//np.maximum(nz,1)
        hi=ceildiv(m@base[i][1],np.maximum(nz,1))
        check(np.all((-Q//32<=lo)&(lo<=hi)&(hi<=Q//4)))
        inner_lo=(nz*((lo*(Q-lo))//Q)).sum(1)//N
        inner_hi=ceildiv((nz*ceildiv(hi*(Q-hi),Q)).sum(1),N)
        check(np.all((-Q//16<=inner_lo)&(inner_lo<=inner_hi)&(inner_hi<=Q//4)))
        for j in ids:
            # Both T slopes are positive, so the upper direction alone suffices here.
            d=ceildiv(m@change[j][1],np.maximum(nz,1))
            check(np.all(abs(d)<=Q//2))
            piece=ceildiv(np.maximum(d*(Q-2*lo),d*(Q-2*hi)),Q)
            v=ceildiv((piece*nz).sum(1),B)
            check(np.all(abs(v)<=3*Q//4))
            g=ceildiv(np.maximum(v*(Q-2*inner_lo),v*(Q-2*inner_hi)),3*Q)
            cols.append(g)
    return np.stack(cols,axis=1)


def exact(data,m,j):
    i=next(i for i,v in enumerate(SLOTS) if j in v)
    sz=m@np.array(data["counts"])
    def amount(k):
        return sum(int(a)*Fraction.from_float(b) for a,b in zip(m,k))
    y=list(map(amount,zip(*data["original"][i])))
    d=list(map(amount,zip(*data["change"][j])))
    total=int(m@np.array(data["requests"]))
    h=sum(s*(1-s/int(n)) for s,n in zip(y,sz) if n)/int(sz.sum())
    u=sum(b*(1-2*s/int(n)) for b,s,n in zip(d,y,sz) if n)
    return u*(1-2*h)/(3*total)


def run():
    raw=(Path(__file__).resolve().parent/"last_conditional_remaining_v1.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest()==PIN)
    data=json.loads(raw)
    prepared=checks(data)
    weights=[]
    values=[]
    tested=0
    for m,w in exhaustive.blocks(12,32768):
        g=slopes(prepared,m)
        for k in (0,len(m)-1):
            for j in range(5):
                t=Q*exact(data,m[k],j)
                check(t<=int(g[k,j]))
                tested+=1
        weights.append(w)
        values.append(g)
    w=np.concatenate(weights)
    g=np.vstack(values)
    check(len(w)==1352078 and int(w.sum())==M and np.all(w>0))
    # A feasible tail weighting. Choose small first upper slopes, break ties by order.
    order=np.argsort(g[:,0],kind="stable")
    cap=20*w[order]
    take=np.minimum(cap,np.maximum(0,M-np.cumsum(cap)+cap))
    check(int(take.sum())==M and np.all((0<=take)&(take<=cap)))
    active=take>0
    # Python integer sums avoid overflow in the weighted products.
    numerators=[sum(int(a)*int(b) for a,b in zip(take[active],col))
                for col in g[order[active]].T]
    check(max(numerators)<0)
    denom=M*Q
    return dict(source=PIN,scale=Q,enumerated=len(w),ordered=M,active=int(active.sum()),
                probes=tested,partial=int(((take>0)&(take<cap)).sum()),
                witness=hashlib.sha256(take.astype("<i8").tobytes()).hexdigest(),
                numerators=[str(v) for v in numerators],denominator=str(denom),
                ceilings=[float(Fraction(v,denom)) for v in numerators],upper=0,solution=[0]*5)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
