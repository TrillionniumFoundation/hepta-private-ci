"""Station-specific lower bounds for all convex mixtures of mass assignments, including rounding."""
from fractions import Fraction
from pathlib import Path
import sys

from reg48_cpu import ASSIGN,D,GRID,K,ORDERS,read,wire,check


def dot(u,v):
    return sum(x*y for x,y in zip(u,v,strict=True))


def one(case):
    path,m,old,rows,ref=case
    w=sum(m)
    heads=[p for a,b,*p in rows]
    deployed=[GRID[j] for j in path]
    cols=list(zip(*deployed,strict=True))
    base=[sum(v) for v in cols]
    q=[(dot(p,base)+K//2)//K for p in heads]
    t=sum(a*x**2+b*(x-D)**2 for x,(a,b,*_) in zip(q,rows,strict=True))
    check(t==ref[1])
    grad=[2*((a+b)*x-D*b) for x,(a,b,*_) in zip(q,rows,strict=True)]
    err=sum(abs(g) for g in grad)//2
    h=[dot(v,grad) for v in zip(*heads,strict=True)]
    # Cost of putting a unit of mass on each of the 462 deployed actions.
    impact=[dot(h,v) for v in deployed]
    unrestricted=dot(sorted(impact),sorted(m,reverse=True))
    restricted=min(dot(m,[impact[int(j)] for j in idx]) for idx in ASSIGN)
    uniform=Fraction(sum(impact),K)
    check(Fraction(unrestricted,w)<=Fraction(restricted,w)<=uniform)
    anchor=t-dot(grad,q)-err
    free=anchor-((-unrestricted)//w)
    limited=anchor-((-restricted)//w)
    check(free<=limited<=min(ref[0],ref[1],ref[3]))
    # A discrete lower bound if each support point may choose its own deployment weights.
    box=0
    for a,b,*p in rows:
        if a+b:
            values=[dot(p,v) for v in deployed]
            lo,hi=min(values),max(values)
            ideal=min(hi,max(lo,(2*b*D+a+b)//(2*(a+b))))
            box+=a*ideal**2+b*(D-ideal)**2
    check(box<=min(ref[0],ref[1],ref[3]))
    return dict(free=max(box,free),axes=max(box,limited),any=box,rounding=err,
                reset=t,pure=ref[4],actual=ref[0])


def run(src):
    rows=[one(case) for case in read(src)]
    def report(g,sites):
        def quantify(k):
            margins={s:rows[s*3+g]["pure"]-rows[s*3+g][k] for s in sites}
            worst=max(margins,key=margins.get)
            return [sum(margins.values()),worst,sum(margins.values())-margins[worst]]
        return {k:quantify(k) for k in ("free","axes","any","actual","reset")}
    return dict(ledger=rows,six=[report(g,range(6)) for g in range(3)],
                four=[report(g,range(2,6)) for g in range(3)])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]).read_bytes())))
