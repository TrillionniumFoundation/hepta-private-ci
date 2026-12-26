"""Finite action saddle points, with exact support reconstruction and rowwise dual tests."""
from fractions import Fraction as F
from math import lcm

from scipy.optimize import linprog
import numpy as np

from ..student_teacher_crossmix.robust import eliminate

MODES=("single","three","balanced","all")


def check(flag):
    if not flag:
        raise AssertionError("menu certificate rejected")


def allowed(tag,mode):
    check(mode in MODES)
    return mode in ("balanced","all") or len(set(tag))==(3 if mode=="three" else 1)


def equations(name,mode):
    # First three characters identify the teacher at each worker.
    row=[1]
    if mode=="balanced":
        row.extend(int(name[j]==letter) for j in range(3) for letter in "01")
    return row


def multiply(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def frontier(options):
    # Reverse lexicographic order ensures a later vector cannot dominate an earlier one.
    chosen={}
    for key in sorted(options,key=lambda k:options[k],reverse=True):
        a,b,c,d=options[key]
        if not any(b<=y and c<=z and d<=w for _,y,z,w in chosen.values()):
            chosen[key]=(a,b,c,d)
    return chosen


def ratios(vector,mass):
    return tuple(F(v,n) for v,n in zip(vector,mass,strict=True))


def checked(choices,mass,mode,reference):
    keys=[k for k in sorted(choices) if allowed(k[:3],mode)]
    data=[[v-ref for v,ref in zip(ratios(choices[k],mass),reference,strict=True)] for k in keys]
    columns=[equations(k,mode) for k in keys]
    m=[list(row) for row in zip(*columns,strict=True)]
    b=[F(1)]+[F(1,3)]*(len(m)-1)
    a=np.array(data,dtype=np.float64)
    n=len(keys)
    lp=linprog([0]*n+[-1],A_ub=np.c_[-a.T,np.ones(4)],b_ub=[0]*4,
               A_eq=np.c_[np.array(m),np.zeros(len(m))],b_eq=list(map(float,b)),
               bounds=[(0,None)]*n+[(None,None)],method="highs-ds",
               options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9})
    check(lp.success)
    support=[i for i,p in enumerate(lp.x[:-1]) if p>1e-10]
    prices=[j for j,v in enumerate(lp.ineqlin.marginals) if v< -1e-10]
    active=[j for j,v in enumerate(lp.ineqlin.residual) if v<1e-9]
    toll=[i for i,v in enumerate(lp.lower.marginals[:-1]) if v<1e-9]
    controls=[[row[i] for i in support]+[0] for row in m]
    levels=[[data[i][j] for i in support]+[-1] for j in active]
    prior=list(lp.x[support])+[float(lp.x[-1])]
    try:
        weights=eliminate(controls+levels,b+[0]*len(active),prior)[:-1]
    except (AssertionError,ValueError,RuntimeError):
        weights=eliminate(controls,b,prior)[:-1]
    check(min(weights)>=0 and sum(weights)==1)
    check(all(multiply(x[:-1],weights)==y for x,y in zip(controls,b,strict=True)))
    actual=[multiply(weights,[data[i][j] for i in support]) for j in range(4)]
    worst=min(actual)
    system=[[1]*len(prices)+[0]*len(m)]
    rows=[[data[i][j] for j in prices]+[-v for v in columns[i]] for i in toll]
    hint=list(-lp.ineqlin.marginals[prices])+list(-lp.eqlin.marginals)
    try:
        cert=eliminate(system+rows,[1]+[0]*len(toll),hint)
    except (AssertionError,ValueError,RuntimeError):
        cert=eliminate(system,[1],hint)
    q=[F(0)]*4
    for j,price in zip(prices,cert[:len(prices)],strict=True):
        q[j]=price
    check(sum(q)==1 and min(q)>=0)
    lam=cert[len(prices):]
    lam[0]+=max(multiply(x,q)-multiply(c,lam) for x,c in zip(data,columns,strict=True))
    bound=multiply(b,lam)
    check(worst<=bound)
    return dict(baseline=list(map(str,reference)),weights={keys[i]:str(v) for i,v in zip(support,weights,strict=True) if v},
                gaps=list(map(str,actual)),prices=list(map(str,q)),multipliers=list(map(str,lam)),
                lower=str(worst),upper=str(bound),exact=worst==bound)


def validate_full(options,mass,mode,solution):
    # Scale by a common denominator. Integer arithmetic here uses unbounded Python ints.
    q=tuple(map(F,solution["prices"]))
    lam=tuple(map(F,solution["multipliers"]))
    base=tuple(map(F,solution["baseline"]))
    coeff=[v/d for v,d in zip(q,mass,strict=True)]
    scale=lcm(*(v.denominator for v in [*coeff,*lam,multiply(q,base)]))
    a,b,c,d=(int(x*scale) for x in coeff)
    verified={}
    for tag,menu in options.items():
        if allowed(tag,mode):
            threshold=int((multiply(equations(tag,mode),lam)+multiply(q,base))*scale)
            gap=threshold-max(a*x+b*y+c*z+d*w for x,y,z,w in menu.values())
            check(gap>=0)
            verified[tag]=str(F(gap,scale))
    return verified
