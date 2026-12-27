"""Exact certificates for worst simultaneous gross margin minus four nonnegative fees."""
from fractions import Fraction as F

import numpy as np
from scipy.optimize import linprog


def require(ok):
    if not ok:
        raise ValueError("invalid simultaneous certificate")


def exact(rows,n):
    """First full-rank subsystem. Candidate solution is always rechecked against exact constraints."""
    basis={}
    for values in rows:
        line=list(map(F,values))
        for k,vector in basis.items():
            coeff=line[k]
            if coeff:
                line=[x-coeff*y for x,y in zip(line,vector)]
        col=next((j for j in range(n) if line[j]),None)
        if col is None:
            continue
        pivot=line[col]
        line=[x/pivot for x in line]
        for k,vector in list(basis.items()):
            if vector[col]:
                basis[k]=[x-vector[col]*y for x,y in zip(vector,line)]
        basis[col]=line
        if len(basis)==n:
            return [basis[i][-1] for i in range(n)]
    raise ValueError("rank deficiency")


def check(rows,price,margin,w):
    require(0<len(w)<=5 and sum(w.values())==1 and min(w.values())>0)
    require(len(price)==4 and min(price)>=0)
    require(all(sum(rows[i][j]*v for i,v in w.items())>=0 for j in range(1,5)))
    require(sum(rows[i][0]*v for i,v in w.items())==margin)
    for name,u in rows.items():
        val=u[0]-sum(p*a for p,a in zip(price,u[1:],strict=True))
        require(val>=margin and (name not in w or val==margin))
    return dict(price=list(map(str,price)),margin=str(margin),dual={i:str(v) for i,v in w.items()})


def solve(rows):
    names=list(rows)
    low=min(x[0] for x in rows.values())
    for key,x in rows.items():
        if x[0]==low and min(x[1:])>=0:
            return check(rows,[F(0)]*4,F(low),{key:F(1)})
    u=np.array(list(rows.values()),dtype=float)
    A=np.column_stack((np.ones(len(rows)),u[:,1:]))
    A/=np.maximum(1,np.max(abs(A),axis=0))
    opt=linprog([-1,0,0,0,0],A_ub=A,b_ub=u[:,0],bounds=[(None,None)]+[(0,None)]*4,
                method="highs-ds",options={"primal_feasibility_tolerance":1e-9,
                                          "dual_feasibility_tolerance":1e-9})
    require(opt.success)
    # A positive dual row forces equality. At a basic optimum, remaining dimensions
    # are determined by zero prices or additional tight comparison rows.
    weights=-opt.ineqlin.marginals
    support=np.flatnonzero(weights>1e-11).tolist()
    equations=[]
    for k in support:
        x=rows[names[k]]
        equations.append([1,*x[1:],x[0]])
    for j in range(1,5):
        if abs(opt.x[j])<1e-8:
            equations.append([int(j==k) for k in range(5)]+[0])
    for k in np.argsort(opt.ineqlin.residual,kind="stable"):
        if opt.ineqlin.residual[k]<1e-7:
            x=rows[names[k]]
            equations.append([1,*x[1:],x[0]])
    rate,*p=exact(equations,5)
    system=[[1]*len(support)+[1]]
    for j in [j for j in range(1,5) if p[j-1]]+list(range(1,5)):
        if abs(opt.lower.marginals[j])<1e-8:
            system.append([rows[names[k]][j] for k in support]+[0])
    dual=exact(system,len(support))
    return check(rows,p,rate,{names[k]:w for k,w in zip(support,dual,strict=True) if w})
