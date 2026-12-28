"""Discover rational witnesses. Verification uses only the standard library."""
from fractions import Fraction as F
import sys

import numpy as np
from scipy.optimize import linprog

from market_pool import BASE,IDS,PEOPLE,STATES,blend,body,rays,read,require,verify


def generate():
    v,f=read()
    cases=dict(rays(v))
    columns=tuple(cases)
    n=len(columns)*len(IDS)
    eq=[]
    ge=[]
    budgets=[]
    lower=[]
    for key,coeff in cases.items():
        w,h=blend(v,f,coeff)
        x={i:np.zeros(n) for i in IDS}
        start=columns.index(key)*len(IDS)
        for j,i in enumerate(IDS):
            x[i][start+j]=1.
        for s in STATES:
            members=[p for p in PEOPLE if s&p]
            eq.append(sum(x[s,p] for p in members))
            budgets.append(float(w[s]))
            for sub in STATES:
                if not sub&~s and sub!=s:
                    ge.append(sum(x[s,p] for p in members if sub&p))
                    lower.append(float(w[sub]))
            for p in members:
                if len(members)>=3:
                    ge.append(x[s,p])
                    lower.append(float(h))
                for j in PEOPLE:
                    if j&s==0:
                        ge.append(x[s|j,p]-x[s,p])
                        lower.append(-int(key==BASE))
    trial=linprog(np.arange(n)%11,-np.array(ge),-np.array(lower),eq,budgets,method="highs-ds")
    require(trial.success,trial.message)
    solution=[F(float(x)).limit_denominator(10**6) for x in trial.x]
    result={}
    for j,key in enumerate(columns):
        result[key]=list(map(str,solution[j*len(IDS):(j+1)*len(IDS)]))
    verify(result)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(body(generate())+b"\n")
