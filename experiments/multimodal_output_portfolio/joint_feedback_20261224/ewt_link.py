"""Bayes action and two-sided conditional regret bounds for the bounded log score."""
import numpy as np
from bounded_risk import PRIMARY, RISK, PIVOT, curve, terms
from ewt_score import LEVEL, undo
from resource_opt import require


def evaluate(u):
    return curve(1.+np.log(np.maximum(u, np.finfo(float).tiny))/LEVEL, .5, PRIMARY)


def constants():
    lo, hi = terms(PRIMARY)
    bound = .5*sum(np.exp(-a*PIVOT) for a in RISK)
    b = 1.+max(RISK)/(LEVEL*lo)
    return float(lo*bound/(LEVEL*b)), float(hi*bound/LEVEL)


def bayes(p):
    """Solve q_i / g(q_i) = Z p_i, sum_i q_i = 1. Support zeros never get mass."""
    require(np.isfinite(p).all() and p.min() >= 0 and abs(p.sum(-1)-1.).max() < 1.e-12, "law")
    # At unit mass sum q/g lies between these two constants.
    lo, hi = terms(PRIMARY)
    base = .5*sum(np.exp(-a*PIVOT) for a in RISK)
    low = np.full(p.shape[:-1]+(1,), 1./(base*hi))
    high = np.full_like(low, 1./(base*lo))
    for _ in range(55):
        z = .5*(low+high)
        # Use the decreasing logistic extension beyond q=1 for infeasible trial normalizers.
        a, b = lo*base*z*p, hi*base*z*p
        for _ in range(51):
            v = .5*(a+b)
            more = v < p*z*evaluate(v)[1]
            a, b = np.where(more, v, a), np.where(more, b, v)
        more = v.sum(-1, keepdims=True) < 1.
        low, high = np.where(more, z, low), np.where(more, high, z)
    v = v/v.sum(-1, keepdims=True)
    require(abs(undo(v)-p).max() < 2.e-13, "inverse link")
    return v


def regret(p, q):
    action = bayes(p)
    implied = undo(q)
    require(not ((p > 0.) & (implied == 0.)).any(), "absolute continuity")
    diff = (p*(evaluate(q)[0]-evaluate(action)[0])).sum(-1)
    ratio = np.divide(p, implied, out=np.ones_like(p), where=p > 0.)
    kl = (p*np.log(ratio)).sum(-1)
    return diff, kl
