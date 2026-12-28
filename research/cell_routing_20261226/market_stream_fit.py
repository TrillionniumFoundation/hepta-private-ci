"""Find two exact tables per nonnegative type, covering earlier good-type releases."""
from fractions import Fraction as F
import sys
import numpy as np
from scipy.optimize import linprog

from market_advance import BASE,GOOD,IDS,N,PAIRS,PEOPLE,STATES,blend,body,budget,read,require,validate


def solve(v,f,k):
    left={k:F(1)}
    both={k:F(1),BASE:F(budget(v[k]),2)}
    a=[]
    b=[]
    def add(row,rhs):
        a.append(-row)
        b.append(-float(rhs))
    eye=np.eye(2*N)
    for j,mix in enumerate((left,both)):
        w,h=blend(v,f,mix)
        x={p:eye[i+j*N] for i,p in enumerate(IDS)}
        for s in STATES:
            active=[p for p in PEOPLE if s&p]
            add(-sum(x[s,p] for p in active),-w[s])
            for t in STATES:
                if not t&~s:
                    add(sum(x[s,p] for p in active if t&p),w[t])
            if len(active)>2:
                for p in active:
                    add(x[s,p],h)
        for s,p,l in PAIRS:
            add(x[s|l,p]-x[s,p],0)
    for i in range(N):
        add(eye[i+N]-eye[i],0)
    result=linprog(np.arange(2*N)%7,a,b,method="highs-ds")
    require(result.success,result.message)
    parts=[F(float(x)).limit_denominator(10**6) for x in result.x]
    for row,mix in zip((parts[:N],parts[N:]),(left,both),strict=True):
        validate(*blend(v,f,mix),F(0),dict(zip(IDS,row,strict=True)))
    require(all(parts[i]<=parts[i+N] for i in range(N)),"irreversible")
    return [list(map(str,parts[:N])),list(map(str,parts[N:]))]


if __name__=="__main__":
    v,f=read()
    sys.stdout.buffer.write(body({k:solve(v,f,k) for k in GOOD})+b"\n")
