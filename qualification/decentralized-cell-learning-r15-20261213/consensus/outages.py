"""Predictable pauses, a shared budget of debt, and a direct scheduler cross-check."""
from functools import lru_cache
from delayed import F, P, Q, finite, outcomes, scale, tail_certificate, vertices


def verify():
    rows=[]
    count=0
    for delay in (1,2,3,4):
        u,policy=scale(P,Q,delay,20)
        limit=tail_certificate(P,Q,delay,u,policy)[-1]

        @lru_cache(None)
        def worst(n,d,r,b):
            if d<=0:
                return F(1)
            if n==0:
                return F(0)
            # The choice to lose a slot precedes its outcome.
            paused = worst(n-1,d-1,r,b-1) if b else F(0)
            def step(x,y):
                if d<=x:
                    return F(1)
                remaining=r or delay*y
                return worst(n-1,d-x+int(remaining==1),max(0,remaining-1),b)
            laws=([(0,0,1-P),(1,0,P)],) if r else tuple(outcomes(P,Q,t) for t in vertices(P,Q))
            return max(paused,max(sum(w*step(x,y) for x,y,w in law) for law in laws))

        for n in (2,5,10,18):
            for gap in (1,2,3,7):
                for b in range(min(4,n)+1):
                    at_front=F(1) if b>=gap else finite(P,Q,delay,n-b,gap-b)
                    assert worst(n,gap,0,b)==at_front
                    count+=1
        rows.append(dict(delay=delay,initial_gap=7,
                         lifetime_by_budget=[str(1-u[7-b]/limit) for b in range(4)]))
    return dict(finite_scheduler_checks=count, examples=rows)
