"""Independent witness check with high precision and explicit eight-event projection.

Requires mpmath. This replays only the local certificate, not the search.
"""
from functools import cache
import json
from pathlib import Path
import sys

import mpmath as mp

SIZES = [*range(1,33),1024,65536,10**6,10**9,2**40,10**18]


def demand(v):
    if not v:
        raise ValueError("witness")


def verify(doc):
    demand(doc["precision"]==86 and not doc["settlement"] and not doc["active"])
    mp.mp.dps = 112
    d = mp.mpf(7)/20
    probs = [d/4]*4+[(1-d)/4]*4
    weights = []
    for i in range(8):
        b = mp.sqrt((1-d)/d) if i<4 else -mp.sqrt(d/(1-d))
        g = (1,1,1) if i%4==0 else tuple(1 if i%4-1==j else -1 for j in range(3))
        weights.append([probs[i]*mp.sqrt(2)*u for u in (b,*g,*(b*a for a in g))])
    nchecks = 0
    gaps = []
    worst = mp.mpf(0)

    @cache
    def inverse(v):
        # 8/9 v <= u <= 5/6 v for v<=0. The residual check is independent
        # of how the two initial secant points are chosen.
        if v==0:
            return mp.mpf(0)
        demand(v<0)
        def eq(x):
            return 48*x+3*mp.log(mp.cosh(x))-40*v
        u = mp.findroot(eq,(8*v/9,5*v/6),tol=mp.mpf("1e-103"))
        demand(abs(eq(u))<mp.mpf("1e-101"))
        return u

    cases = [(k,name) for k in SIZES for name in ("complete","deadline")]
    for row,(k,mode) in zip(doc["rows"],cases,strict=True):
        demand((row["k"],row["mode"])==(k,mode))
        c = mp.mpf(3)/(20*k)
        factor = mp.exp(mp.mpf(-51)/(160*k))
        def output(n):
            return (1-factor**n)/(1-factor**k)
        def value(m):
            return -(output(m)-1)**2-c*m
        u = row["peak"]
        demand(0<=u<=k)
        distances = [value(u)-value(q) for q in (u-1,u+1) if 0<=q<=k]

        def early(n):
            z,r = divmod(n,4)
            return [z+1]*r+[z]*(4-r)

        def payoff(x,j):
            return -sum((output(v)-int(i==j))**2 for i,v in enumerate(x))

        @cache
        def evaluate(n):
            x = early(n)
            y = [payoff(x,j) for j in range(4)]
            for j,v in enumerate(x):
                add = min(k-n,max(0,u-v))
                z = x[:]
                z[j] += add
                y.append(inverse(payoff(z,j)-add*c))
            norm2 = sum(sum(weights[i][j]*y[i] for i in range(8))**2
                        for j in range(7 if mode=="complete" else 1))
            a = sum(h*p for h,p in zip(y,probs,strict=True))-c*n
            return inverse(a-mp.mpf(3)/20*(mp.sqrt(1+norm2)-1))

        choices = row["by_residue"]
        demand(len(choices)==min(k+1,4))
        for j,n in enumerate(choices):
            demand(0<=n<=k and n%4==j)
            distances.extend(evaluate(n)-evaluate(z) for z in (n-4,n+4) if 0<=z<=k)
        best = sum(row["early"])
        demand(early(best)==row["early"] and best in choices)
        distances.extend(evaluate(best)-evaluate(n) for n in choices if n!=best)
        claimed_gap = mp.mpf(row["minimum_margin"])
        demand(0<claimed_gap<=min(distances))
        gaps.append(min(distances))
        a,b = map(mp.mpf,row["interval"])
        exact = evaluate(best)
        demand(a<=exact<=b and b-a<mp.mpf("1e-68"))
        worst = max(worst,abs(exact-(a+b)/2))
        nchecks += len(distances)
    return dict(cases=len(cases),strict_inequalities=nchecks,
                min_gap=mp.nstr(min(gaps),18),max_midpoint_difference=mp.nstr(worst,18),
                digits=mp.mp.dps,mpmath=mp.__version__,active=False,settlement=False)


if __name__=="__main__":
    d = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps(verify(d),sort_keys=True))
