"""Finite post hoc upper bounds with rational primal and dual checks."""
from fractions import Fraction as F
from math import lcm
import numpy as np
from scipy.optimize import linprog

from .support import require

ZERO = F(0)
ONE = F(1)


def solve_equal(rows, result):
    """Solve an exact nonsingular subsystem. Decline inconsistent or deficient ranks."""
    if len(rows)==0:
        return []
    n = len(rows[0])
    if not n:
        return []
    a = [[F(x) for x in row]+[F(z)] for row,z in zip(rows,result,strict=True)]
    for j in range(n):
        choices = [i for i in range(j,len(a)) if a[i][j]]
        if not choices:
            return None
        i = choices[0]
        a[j],a[i] = a[i],a[j]
        a[j] = [v/a[j][j] for v in a[j]]
        for other in range(len(a)):
            if other==j or not a[other][j]:
                continue
            a[other] = [x-a[other][j]*y for x,y in zip(a[other],a[j],strict=True)]
    if any(row[-1] for row in a[n:]):
        return None
    return [row[-1] for row in a[:n]]


def weighted(data):
    """Use integer coefficients until rational reconstruction."""
    scores,sizes,labels = data
    factor = lcm(*map(int,sizes))
    weight = np.array([factor//int(n) for n in sizes], dtype=object)
    values = weight@scores.astype(object)
    return factor,weight,values


def shrink(scores,cap):
    # Nonpositive columns are unnecessary. Then negative-only rows force eliminations.
    cols = np.nonzero((cap>0) & (scores.max(axis=0)>0))[0]
    removed = []
    while len(cols):
        net = scores[:,cols]
        urgent = net.max(axis=1)<=0
        cut = (net[urgent]<0).any(axis=0)
        if not cut.any():
            break
        removed.append(int(cut.sum()))
        cols = cols[~cut]
    return cols,removed


def canonical_primal(x, a, limits):
    free = [j for j,t in enumerate(x) if min(t,limits[j]-t)>1e-7]
    values = [F(k) if t>k/2 else ZERO for k,t in zip(limits,x)]
    for j in free:
        values[j] = ZERO
    if free:
        equation = []
        rhs = []
        for i,net in enumerate(np.asarray(a,dtype=np.float64)@x):
            if abs(net)<1e-7 and any(a[i][j] for j in free):
                equation.append([a[i][j] for j in free])
                rhs.append(-sum(w*v for w,v in zip(a[i],values)))
        ans = solve_equal(equation,rhs) if equation else None
        for idx,j in enumerate(free):
            values[j] = ans[idx] if ans is not None else F(float(x[j])).limit_denominator(100000)
    return values


def canonical_dual(raw, a, coeff):
    active = [i for i,w in enumerate(raw) if w>1e-9]
    out = [ZERO]*len(a)
    if not active:
        return out
    equations,rhs = [],[]
    for j,b in enumerate(coeff):
        if not any(a[i][j] for i in active):
            continue
        if abs(float(b)+sum(raw[i]*a[i][j] for i in active))<1e-8:
            equations.append([a[i][j] for i in active])
            rhs.append(-b)
    ans = solve_equal(equations,rhs) if equations else None
    for idx,i in enumerate(active):
        value = ans[idx] if ans is not None else F(float(raw[i])).limit_denominator(10000000)
        out[i] = max(ZERO,value)
    return out


def dual_bound(a,b,prices,cap):
    require(all(v>=0 for v in prices))
    changed = [x+sum(p*y for p,y in zip(prices,col) if p and y) for x,col in zip(b,zip(*a))]
    return sum(k*max(v,ZERO) for k,v in zip(cap,changed))


def feasible(a,cap,z):
    return (all(0<=x<=k for x,k in zip(z,cap,strict=True))
            and all(sum(c*v for c,v in zip(row,z) if c and v)>=0 for row in a))


def certificate(data, weights, cap):
    a,sizes,hist = data
    factor,_,values = weights
    denom = factor*468*len(sizes)
    raw = F(int(values@cap),denom)
    ceiling = F(int(np.maximum(0,values)@cap),denom)
    safe = F(int(values@(cap*(a.min(axis=0)>=0))),denom)
    cols,cuts = shrink(a,cap)
    mult = [int(cap[j]) for j in cols]
    prices = [F(int(values[j]),factor) for j in cols]
    sub = a[:,cols]
    greedy = np.array([k if b>0 else 0 for b,k in zip(prices,mult)],dtype=np.int64)
    scale = F(1,468*len(sizes))
    proof = dict(cuts=cuts)
    if np.all(sub@greedy>=0):
        kind = "direct"
        low = high = F(int(values[cols]@greedy),denom)
    else:
        # Floating result proposes candidates only. The report checks every bound exactly.
        suggestion = linprog(-np.array(prices,dtype=float),A_ub=-sub,
                           b_ub=np.zeros(len(sizes)),bounds=[(0,m) for m in mult],method="highs")
        rows = sub.tolist()
        if suggestion.success:
            z = canonical_primal(suggestion.x,rows,mult)
            y = canonical_dual(-suggestion.ineqlin.marginals,rows,prices)
        else:
            z,y = [ZERO]*len(mult),[ZERO]*len(rows)
        if not feasible(rows,mult,z):
            z = [ZERO]*len(mult)
        require(feasible(rows,mult,z))
        value = sum(c*v for c,v in zip(prices,z))*scale
        low = max(safe,value)
        high = dual_bound(rows,prices,y,mult)*scale
        kind = "rational" if low==high else "interval"
        proof.update(deltas=[[int(i),str(v)] for i,v in enumerate(y) if v],
                     policy=[[int(j),str(value)] for j,value in zip(cols,z) if value],
                     safe=bool(value<safe), status=int(suggestion.status))
    require(ZERO <= safe <= low <= high <= ceiling and raw<=ceiling)
    covered = (hist@cap).tolist()
    return (raw,ceiling,safe,low,high,kind,len(cols),covered[2],covered[3],
            covered[0]+covered[1]), proof
