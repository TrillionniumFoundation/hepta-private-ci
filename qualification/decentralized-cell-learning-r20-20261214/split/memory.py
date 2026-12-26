"""Exhaustive exact-integer distinguishability checks for small balanced designs."""
from itertools import combinations,product
from functools import reduce
from operator import xor
from math import comb
from fractions import Fraction as F
import json

def symbols(d):
    z=[]
    for i in range(d):
        forbidden={reduce(xor,r,0) for k in range(6) for r in combinations(z,k)}
        z.append(next(v for v in range(len(forbidden)+1) if v not in forbidden))
    m=max(z).bit_length()
    assert 1<<m<=2*(1+sum(comb(d-1,k)for k in range(6)))
    assert all(reduce(xor,r,0) for k in range(1,7) for r in combinations(z,k))
    return z,m

def rows(a,m):
    return [tuple(1-2*((u&i).bit_count()%2) for i in a) for u in range(1<<m)]

def design(d,q=1):
    a,m=symbols(d)
    xx=rows(a,m)
    triples=list(combinations(range(d),3))
    M=d**3*q**2;n=2*M*len(xx);p=d+1
    N=n+2+p;H=n+32+p;E=(n+4)**2+n**2
    L=E*((n+2)*(H-p)+2*n)-8*n*N
    assert 2*L>E*(n+2)*H
    scale=(n+32)*4*N*N*H*((n+2)*M)**2
    seen=set()
    for signs in product((*range(-q,0),*range(1,q+1)),repeat=len(triples)):
        adjacency=[[[]for _ in range(d)]for _ in range(d)]
        for (i,j,k),t in zip(triples,signs):
            for g,b,c in ((i,j,k),(j,i,k),(k,i,j)):
                adjacency[g][b].append((c,t))
                adjacency[g][c].append((b,t))
        fingerprint=[]
        for xi,x in enumerate(xx):
            for g in range(d):
                w=[sum(t*x[c] for c,t in entries)for entries in adjacency[g]]
                delta=sum(v*y for v,y in zip(w,x))
                r=sum(y*y for y in w)
                ans=-2*n*M*L*x[g]*delta+n*n*E*(H*r-delta**2)
                fingerprint.append(ans)
                # Evaluate the original updated score by rational arithmetic.
                if d==3 or (xi==0 and g==0):
                    def direct(v):
                        c=F(n,n+2)
                        e=[F(n+4,2*N),-F(n,2*N)]
                        u=[(1-c)*x[g]]+[x[g]*y-c*(i==g)-F(c,M)*v[i] for i,y in enumerate(x)]
                        value=0
                        for e0 in e:
                            j=[q*e0+c*(i==g+1) for i,q in enumerate(u)]
                            value+=sum(jj*jj for jj in j)-sum(v*t for v,t in zip(j,(1,*x)))**2/H
                        return value/(n+32)
                    assert (direct(w)-direct([0]*d))*scale==ans
        code=tuple(fingerprint)
        assert code not in seen
        seen.add(code)
    assert len(seen)==(2*q)**len(triples)
    return dict(d=d,q=q,triples=len(triples),distinct=len(seen),rows=n,append_choices=len(xx),
                exact_score_terms=len(seen)*len(xx)*d)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    for d in range(3,17):symbols(d)
    print(json.dumps([design(d,q) for d,q in ((3,1),(4,1),(5,1),(3,3),(4,2))],indent=2))
