"""Guaranteed simultaneous causal perturbations. Outward-rounded score bounds only."""
from pathlib import Path
from fractions import Fraction as F
from math import isqrt
import json
HERE=Path(__file__).resolve().parent
M=10**9
def sqrt_hi(v):
    assert v>=0
    k=int(isqrt(int(v*M*M)))
    return F(k+1,M)
def calculate(a,n,p,h,threshold,delta,joint=False,flip=False,cap=100):
    # A time-dependent Bernoulli kernel shift by at most delta multiplies
    # E L^2 by no more than 1+delta^2/[theta*(1-theta)] conditionally.
    second=(1+delta**2/(p*(1-p)))**n
    tv=F()
    if joint and h:second*=(1+delta**2/(h*(1-h)))**(n-1)
    if flip and not h:tv=(n-1)*delta
    chi=second-1
    get=lambda k,i:F(a[k][i],M)
    g=get('net',0);C=get('old',0)-cap*get('damage',1)
    H=get('repair',1)+get('damage',1)
    V=get('old',1)+cap*(cap-2)*get('damage',1)
    assert C>0 and g>threshold
    lo=g-sqrt_hi(chi*(H-g*g))-2*tv
    margin=C-sqrt_hi(chi*(V-C*C))-cap*tv
    return lo>threshold and margin>0, int(lo*M),int(margin*M)
def solve(a,n,p,h,t,joint=False,flip=False):
    args=(a,n,F(p,20),F(h,8),F(t,20))
    lo=0;hi=100000
    while hi-lo>1:
        m=(hi+lo)//2
        if calculate(*args,F(m,10**6),joint,flip)[0]:lo=m
        else:hi=m
    ok,v,w=calculate(*args,F(lo,10**6),joint,flip)
    assert ok
    return [lo,v,w]
def main():
    laws=((64,13,0,1),(64,16,1,0),(64,16,0,0),(128,12,0,1),(64,16,2,0),(96,16,0,0))
    orig=json.loads((HERE/'r4_verified.json').read_bytes())
    new=json.loads((HERE/'r5_proof.json').read_bytes())
    assert orig['law_order']==new['ordered']
    out={}
    for name,records in [('r4',orig['tiny_1e9']),('r5',new['scores_1e9'])]:
        out[name]=dict()
        for label,record,params in zip(new['ordered'],records,laws,strict=True):
            out[name][label]=dict(emission=solve(record,*params),ordinary=solve(record,*params,True),
                                  full=solve(record,*params,True,True))
    return out
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
