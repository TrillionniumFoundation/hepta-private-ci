"""Overlap of trimmed subexperiments with one unrestricted report and one erasure."""
from fractions import Fraction as F
from math import comb
import json
from ..simultaneous import binomial,check,B,Q,FULL
from ...power import rounded


def pmf(n,p,scale):
    vals,_,s=binomial(n,p)
    return [a*scale//s[-1] for a,_ in vals]


def product(v,k,bits):
    """k independent positions, coefficients below the radix (including endpoint)."""
    width=(bits*k)//8+1
    check(all(type(x) is int and x>=0 for x in v) and sum(v)<=1<<bits and k>=1)
    poly=int.from_bytes(b"".join(x.to_bytes(width,"little") for x in v),"little")
    return poly**k,width


def rectangle(p,k,bits,l,u,s):
    """Encoded sum distribution with a minimum and maximum in disjoint bands."""
    check(l+s<=u and u+s<=len(p))
    total=0
    for a,b,sign in ((l,u+s,1),(l+s,u+s,-1),(l,u,-1),(l+s,u,1)):
        val,width=product(p[a:b],k,bits)
        total+=sign*(val<<(8*width*(a-l)*k))
    length=k*(u+s-1-l)+1
    buf=total.to_bytes(width*length,"little")
    return [int.from_bytes(buf[i:i+width],"little") for i in range(0,len(buf),width)]


def proof(m,weight,lo,mid,hi,s,bits=24):
    """Only use common cores with minima below mid and maxima at or above mid."""
    check(4<=m<=32 and type(weight) is int and weight>=1 and 1<=bits<=64)
    check(0<lo<mid<hi<=B and s>0 and (hi-mid)%s==(mid-lo)%s==0)
    scale=1<<bits
    q,p=(pmf(B,prob,scale) for prob in (Q,FULL))
    k=m-3
    overlap=0
    groups=0
    for l in range(lo,mid,s):
        left=weight*sum(q[:l])**2
        for u in range(mid,hi,s):
            right=sum(p[u+s:])**2
            x=rectangle(q,k,bits,l,u,s)
            y=rectangle(p,k,bits,l,u,s)
            # True product likelihood ratio is constant for this sum.
            # The two downward-rounded masses need not have that property.
            overlap+=sum(min(a*left,b*right) for a,b in zip(x,y,strict=True))
            groups+=len(x)
    numerator=comb(m-1,2)*overlap
    den=scale**(m-1)
    value=F(numerator,den)
    missed=value-F(weight,1000)
    return dict(m=m,b=B,weight=weight,lo=lo,mid=mid,hi=hi,step=s,bits=bits,
                numerator=numerator,denominator=den,groups=groups,
                lower=rounded((value,value))[0],miss=rounded((missed,missed))[0])


def run():
    rows=[proof(15,62,3550,3622,3694,6),proof(18,35,3550,3622,3694,2)]
    check(all(x["miss"]>10**21//20 for x in rows))
    return dict(scenarios=rows,unit=10**21,q=str(Q),p=str(FULL),payment=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
