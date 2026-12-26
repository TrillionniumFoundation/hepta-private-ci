"""Outward interval evaluation of the exact stored positive-quadrature surrogate."""
import math
import mpmath as mp
import numpy as np

mp.mp.dps=90
mp.iv.dps=60
iv=mp.iv


def lower(x):
    return mp.make_mpf(x._mpi_[0])


def upper(x):
    return mp.make_mpf(x._mpi_[1])


def point(x):
    # A Python binary64 input is represented exactly before interval operations.
    return iv.mpf(float(x))


def outward(x,direction):
    value=float(x)
    return value if x==0 else math.nextafter(value,direction)


def bounds(value):
    return [outward(lower(value),-math.inf),outward(upper(value),math.inf)]


def partition(problem,x):
    operator=problem.operator
    theta=[point(v) for v in x]
    shift=float(np.max(operator.log_weights+operator.basis@np.asarray(x)))
    total=iv.mpf(0)
    first=[iv.mpf(0) for _ in range(3)]
    for ell,row in zip(operator.log_weights,operator.basis):
        features=[point(v) for v in row]
        term=iv.exp(point(ell)-point(shift)+sum(g*t for g,t in zip(features,theta)))
        total+=term
        for j in range(3):
            first[j]+=term*features[j]
    return point(shift)+iv.log(total),[v/total for v in first]


def evaluate(problem,x,*,multiplier=None):
    x=np.asarray(x,dtype=float)
    if np.any(x<problem.lower) or np.any(x>problem.upper):
        raise ValueError("interval audit point must belong to the exact box")
    psi,gradient=partition(problem,x)
    if problem.target["kind"]=="maximum_corner":
        if np.array_equal(x,problem.corner):
            c=iv.mpf(0)
        else:
            reference,_=partition(problem,problem.corner)
            c=psi-reference
    else:
        c=psi+point(problem.target["value"])
    delta=[point(x[j])-point(problem.base[j]) for j in range(3)]
    q=sum(point(problem.diagonal[j])*delta[j]**2/2 for j in range(3))
    answer=dict(psi=bounds(psi),constraint=bounds(c),quadratic=bounds(q),
        gradient=[bounds(v) for v in gradient],feasible=bool(upper(c)<=0),
        strictly_infeasible=bool(lower(c)>0),interval_decimal_precision=60,
        scope="Exact surrogate with stored binary64 basis and logweights; continuum quadrature error is separate.")
    if multiplier is not None:
        if not math.isfinite(multiplier) or multiplier<0:
            raise ValueError("nonnegative finite scalar multiplier required")
        lam=point(multiplier)
        gradient_l=[point(problem.diagonal[j])*delta[j]+lam*gradient[j] for j in range(3)]
        residual_squared=iv.mpf(0)
        residual_ranges=[]
        for j,g in enumerate(gradient_l):
            lo,hi=lower(g),upper(g)
            if x[j]==problem.lower[j]:
                lo,hi=min(lo,mp.mpf(0)),min(hi,mp.mpf(0))
            elif x[j]==problem.upper[j]:
                lo,hi=max(lo,mp.mpf(0)),max(hi,mp.mpf(0))
            residual=iv.mpf([lo,hi])
            magnitude=max(abs(lo),abs(hi))
            residual_squared+=iv.mpf([0,magnitude])**2
            residual_ranges.append(bounds(residual))
        lagrangian=q+lam*c
        lower_expression=lagrangian-residual_squared/(2*point(problem.strong_convexity))
        answer.update(multiplier=multiplier,lagrangian=bounds(lagrangian),
            normal_cone_residual=residual_ranges,residual_squared_upper=bounds(residual_squared)[1],
            residual_adjusted_lower=outward(lower(lower_expression),-math.inf),
            strong_convexity=problem.strong_convexity)
    return answer
