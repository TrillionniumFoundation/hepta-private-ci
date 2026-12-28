"""Enumeration of every integer step, with direct label multiplication and cold HIA boundaries."""
from fractions import Fraction
from pathlib import Path
import random
import sys

from lineage_rule import D,GRID
from lineage_source import check,digest,wire
import reg50_step as method

K=len(GRID)
T=1024


def raw(rows):
    padded=[[]]*6+[rows]*4
    if not rows:
        return None
    padded[:6]=[rows[:1]]*6
    trace=[[i,j,sum((p[j]-1024*y)**2 for p,y in part)]
           for i,part in enumerate(padded) for j in range(6)]
    return method.paid(padded,trace)


def direct(rows,actions):
    def dot(x,y):
        return sum(a*b for a,b in zip(x,y,strict=True))
    best=end=None
    b=[sum(GRID[j][i] for j in actions) for i in range(6)]
    u=[dot(b,p)-D*K*y for p,y in rows]
    origin=4*dot(u,u)
    for j in sorted(set(actions)):
        v=[K*(dot(GRID[j],p)-D*y) for p,y in rows]
        s=[r-l for l,r in zip(u,v,strict=True)]
        a=4*dot(s,s)
        c=8*T*dot(s,u)
        arr=[origin*T*T+c*x+a*x*x for x in range(T+1)]
        cost=min(arr)
        t=T-arr[::-1].index(cost) if a else 0
        if best is None or cost<best[0]:
            best=cost,j,t
        if end is None or arr[-1]<end[0]:
            end=arr[-1],j
    return best,end


def test(folder):
    keep,fn,rounding=method.load(folder)
    check(keep and rounding(1,2)==1)
    top=method.CAP
    bad=checks=ties=0
    rng=random.Random(831768)
    for a in (0,1,2,3,1024,2048,4096,top-1,top,top+1,2**64-1):
        for b in (0,1,2,3,1023,top//2,max(0,a-1),a,top+1,2**64-1):
            got=fn(a,b)
            if a>top or b>top or (not a and b):
                check(got==2**64-1)
                bad+=1
            else:
                expected=min(T,int(Fraction(T*b,a)+Fraction(1,2))) if a else 0
                check(got==expected)
                checks+=1
    for t in range(T):
        check(fn(2048,2*t+1)==t+1)
        ties+=1
    log=[]
    groups=[]
    for k in range(12):
        rows=[([rng.randrange(1025) for _ in range(6)],rng.randrange(2)) for _ in range(13+k)]
        if k in (0,1):
            rows=[([512]*6,k)]
        groups.append(rows)
        past=groups[-4:-1]
        now=raw(rows)
        history=list(map(raw,past))
        used=[rng.randrange(min(462,k*9+1)) for _ in range(K)]
        choices=method.proposals(now,history,used,fn)
        for arm,r in choices.items():
            old=[] if arm=="reset" else past[:-1] if arm=="previous" else past
            sample=rows*max(1,len(old))
            sample+=[(p[-1:]+p[:-1] if arm=="shuffle" else p,y) for block in old for p,y in block]
            opt,end=direct(sample,used)
            check(opt==(r["score"],r["j"],r["x"]))
            check(end==(T*T*r["edge"],r["endpoint"]))
            log.append([len(set(used)),r["x"]])
    fallback=method.select(None,[461]*462,fn)
    check(fallback["j"]==461 and fallback["x"]==0)
    return dict(boundaries=checks,refusals=bad,ties=ties,decisions=len(log),
                tested=sum(v[0]*(T+1) for v in log),digest=digest(log))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(test(Path(sys.argv[1]))))
