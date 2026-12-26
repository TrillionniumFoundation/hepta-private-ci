"""Minimal primal-only interval evaluator for a transparent qualification-cost ablation."""
import numpy as np
from interval_bound import iv,point,bounds,upper


def partition(problem,x):
    operator=problem.operator
    theta=[point(v) for v in x]
    shift=float(np.max(operator.log_weights+operator.basis@np.asarray(x)))
    total=iv.mpf(0)
    for ell,row in zip(operator.log_weights,operator.basis):
        total+=iv.exp(point(ell)-point(shift)+sum(point(g)*t for g,t in zip(row,theta)))
    return point(shift)+iv.log(total)


def evaluate(problem,x):
    psi=partition(problem,x)
    if problem.target["kind"]=="maximum_corner":
        c=iv.mpf(0) if np.array_equal(x,problem.corner) else psi-partition(problem,problem.corner)
    else:
        c=psi+point(problem.target["value"])
    q=sum(point(problem.diagonal[j])*(point(x[j])-point(problem.base[j]))**2/2 for j in range(3))
    return dict(psi=bounds(psi),constraint=bounds(c),quadratic=bounds(q),feasible=bool(upper(c)<=0))
