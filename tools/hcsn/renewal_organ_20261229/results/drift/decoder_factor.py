"""Exact integer null direction for arbitrary stored FP64 hidden states.
Keep the rank-one addition separate. Dense merging is diagnostic only.
"""
from math import gcd,lcm
from fractions import Fraction as F
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import decoder_guard as g


def ints(x):
    pairs=[float(v).as_integer_ratio() for v in x]
    q=max(b for a,b in pairs)
    return [a*(q//b) for a,b in pairs]+[q],q


def eliminate(row,pivots):
    for j,base in sorted(pivots.items()):
        if row[j]:
            c,d=base[j],row[j]
            row=[c*a-d*b for a,b in zip(row,base)]
            den=gcd(*row) or 1
            row=[x//den for x in row]
    return row


def direction(old,anchor):
    """Return integers n and exponent s. Every protected row annihilates n/2**s exactly."""
    g.need(old.dtype==anchor.dtype==np.float64 and old.ndim==2 and old.shape[1]==64
           and anchor.shape==(64,) and np.all(np.isfinite(old)) and np.all(np.isfinite(anchor)),
           'FP64 rows')
    basis={}
    for x in old:
        a=eliminate(ints(x)[0],basis)
        j=next((j for j,v in enumerate(a) if v),None)
        if j is not None:basis[j]=a
        if len(basis)==65:raise ValueError('protected bank spans all affine keys')
    a=eliminate(ints(anchor)[0],basis)
    j=next((j for j,v in enumerate(a) if v),None)
    if j is None:raise ValueError('anchor in protected row space')
    v=[F(0)]*65
    v[j]=F(1)
    for j,row in sorted(basis.items(),reverse=True):
        v[j]=-sum(k*a for k,a in zip(row,v))/row[j]
    den=lcm(*(a.denominator for a in v))
    n=tuple(int(x*den) for x in v)
    s=(sum(map(abs,n))-1).bit_length()
    return n,s,len(basis)


def key(H,n,s):
    g.need(len(n)==65 and sum(map(abs,n))<=1<<s,'unit L1 norm')
    out=[]
    for x in H:
        a,q=ints(x)
        top=sum(x*y for x,y in zip(a,n))
        k=float(F(top,q<<s))
        g.need(not top or k!=0.,'projection underflow')
        out.append(k)
    return np.asarray(out,dtype=np.float64)


def apply(H,z,patch):
    """Patch the preactivation in a separate branch, then apply the original activation."""
    n,s=patch['numerator'],patch['exponent']
    D=np.array(patch['d'],dtype=np.int64)
    g.need(H.dtype==z.dtype==np.float64 and H.shape==(len(z),64) and
           z.shape==(len(H),len(D)) and np.all(np.isfinite(H)) and np.all(np.isfinite(z)) and
           np.all(np.abs(H)<=1) and np.all((D>=-g.CAP)&(D<=g.CAP)),'application')
    k=key(H,n,s)
    active=k!=0
    out=z.copy()
    out[active]+=k[active,None]*(D/g.R)
    return out


def patch(old,H,z,target,lengths,mode,rule='convex',eps=4):
    """No empty parent columns required. The first new row fixes the direction."""
    g.need(len(H)>0 and len(old)>0 and np.all(np.abs(H)<=1) and np.all(np.abs(old)<=1),
           'bounded FP64 bank required')
    n,s,rank=direction(old,H[0])
    g.need(not np.any(key(old,n,s)),'null direction')
    k=key(H,n,s)
    D,status=g.propose(mode,z,k,target,lengths,rule,eps)
    if status!='commit':return None,dict(status=status,rank=rank)
    cert=g.verify(mode,z,k,target,lengths,D,rule,eps)
    obj=dict(numerator=n,exponent=s,d=D.tolist(),q=g.R)
    return obj,dict(status=status,rank=rank,**cert)
