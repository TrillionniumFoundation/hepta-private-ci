"""Analytic bounds for continuous first-shock recourse; evaluate formulas in ordinary double precision."""
import math
import numpy as np
from scipy.special import ndtr
from merton_signal import (COV, D, FIRST, J, K, R, RATES, S, SECOND, Y, check, condition, density,
                           payoff, score, second)
from resource_opt import require

LIMIT = 9.
WIDTH = 32768


def product(lo, hi, a, b):
    """Elementwise product, given 0 <= lo <= hi and a <= b."""
    return np.where(a >= 0., lo, hi)*a, np.where(b >= 0., hi, lo)*b


def enclosed(x, r, u, b):
    """Enclose true conditional integrals and their gradients over [x-r,x+r] for a fixed plan."""
    y = payoff(x, u, b)
    noise = b @ COV
    var = (noise*b).sum(1)
    du0 = K*u-FIRST-x[:, None]*S
    du1 = r*abs(S)
    cost = np.zeros((2, len(x)))
    du = np.zeros((2, len(x), 4))
    db = np.zeros_like(du)
    for e, a in zip((-1., 1.), RATES):
        z = -a*y+.5*a*a*var
        h = r*a*abs(S @ u)
        low, high = np.exp(z-h), np.exp(z+h)
        d = e*(x-a*(b @ R))/D
        left, right = d-r/D, d+r/D
        flo, fhi = (low*ndtr(left))[:, None], (high*ndtr(right))[:, None]
        plo = (low*density(abs(d)+r/D))[:, None]
        phi = (high*density(np.maximum(abs(d)-r/D, 0.)))[:, None]
        cost[0] += flo[:, 0]/a
        cost[1] += fhi[:, 0]/a
        gu = product(flo, fhi, du0-du1, du0+du1)
        sens = J*b-SECOND+a*noise
        main = product(flo, fhi, sens, sens)
        corr = product(plo, phi, -e*R/D, -e*R/D)
        for i in (0, 1):
            du[i] += gu[i]
            db[i] += main[i]+corr[i]
    return cost, du, db


def tail(u):
    # The second allocation is allowed to depend on x even outside the evaluation region.
    base = Y+FIRST @ u-.5*K*(u @ u)+SECOND.min()-.5*J
    variance = np.diag(COV).max()
    result = 0.
    for a in RATES:
        t = a*abs(S @ u)
        result += math.exp(-a*base+.5*a*a*variance+.5*t*t)*2.*ndtr(t-LIMIT)/a
    return result


def feedback(kind, p, count):
    u = np.array(p["first"])
    grid = LIMIT*(2.*(np.arange(count)+.5)/count-1.)
    if p["last"] is not None:
        b = np.tile(p["last"], (count, 1))
    else:
        b = second(grid, grid, u, float(kind != "independent"))[0]
    check(u)
    check(b)
    return u, grid, b


def interval(u, b, divisions, prove):
    """Enclose one policy's integral. Also support every admissible feedback by its tangent if requested."""
    rows = len(b)
    n = rows*divisions
    r = LIMIT/n
    lo, hi, gap, mass = 0., 0., 0., 0.
    first = np.zeros((2, 4))
    for i in range(0, n, WIDTH):
        idx = np.arange(i, min(n, i+WIDTH))
        x = (idx+.5)*(2.*r)-LIMIT
        # Use the normal survival function on the positive half for numerical stability.
        prob = ndtr(-abs(x)+r)-ndtr(-abs(x)-r)
        require(prob.min() >= 0., "positive band mass")
        p = b[idx//divisions]
        cost, du, db = enclosed(x, r, u, p)
        lo += cost[0] @ prob
        hi += cost[1] @ prob
        if prove:
            first[0] += prob @ du[0]
            first[1] += prob @ du[1]
            gap += prob @ (db[0].min(1)-(db[1]*p).sum(1))
        mass += prob.sum()
    require(abs(mass+2.*ndtr(-LIMIT)-1.) < 5.e-10, "mass")
    upper = hi+tail(u)
    result = dict(n=n, lower=float(lo), upper=float(upper), ce=[score(upper), score(lo)], tail=tail(u))
    if prove:
        initial = first[0].min()-first[1] @ u
        opt = lo+initial+gap
        require(upper >= lo >= opt > 0., "tangent bounds")
        result.update(first=float(-initial), second=float(-gap), opt_lower=float(opt),
                      optimal_ce=[score(upper), score(opt)])
    return result


def solve(job):
    kind, p, rows, refine = job
    u, grid, b = feedback(kind, p, rows)
    v, du, db = condition(grid, grid, u, b)
    chosen = [0, rows//8, rows//4, 3*rows//8, rows//2, 5*rows//8, 3*rows//4, 7*rows//8, rows-1]
    samples = [[float(grid[i]), b[i].tolist()] for i in chosen]
    summary = interval(u, b, refine, kind == "dynamic")
    return dict(kind=kind, rows=rows, refine=refine, samples=samples, **summary)
