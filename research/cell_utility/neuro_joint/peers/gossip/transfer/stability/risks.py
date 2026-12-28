"""Independent vectorized quadratic intervals and exact finite-grid threshold hits."""
import numpy as np

from ..selector import check


GRID = np.arange(1001)/1000
LIMIT = .001


def risk(curves, x):
    base, a, g = np.moveaxis(curves, -1, 0)
    return base - x*(g + a*(1-x))


def vertex(curves):
    _, a, g = np.moveaxis(curves, -1, 0)
    fallback = (g > 0).astype(float)
    return np.clip(np.divide(a+g, 2*a, out=fallback, where=a>0), 0., 1.)


def reference(curves, continuous):
    if continuous:
        return risk(curves, vertex(curves))
    return np.minimum.reduce([risk(curves,x) for x in (0.,.5,1.)])


def radius(a, slope, margin):
    # Positive root of a h² + slope h = max(0, margin), rationalized.
    m = np.maximum(0., margin)
    denom = slope+np.sqrt(slope**2 + 4*a*m)
    return np.divide(2*m, denom, out=(a == 0).astype(float), where=denom>0)


def bounds(curves, refs, extra):
    v = vertex(curves)
    a, g = curves[...,1], curves[...,2]
    left_slope = np.maximum(0., g-a)
    right_slope = np.maximum(0., -a-g)
    margin = refs + np.asarray(extra)[...,None] - risk(curves, v)
    left = np.maximum(0., v-radius(a,left_slope,margin))
    right = np.minimum(1., v+radius(a,right_slope,margin))
    return left, right, margin


def intersections(curves, refs, extra):
    left, right, margin = bounds(curves, refs, extra)
    lo, hi = left.max(axis=-1), right.min(axis=-1)
    ok = (margin >= 0).all(axis=-1) & (lo <= hi)
    return ok, lo, hi


def minimize(curves, continuous):
    check(curves.ndim == 3 and curves.shape[-1] == 3 and np.isfinite(curves).all()
          and (curves[...,1] >= 0).all(), "curve tensor")
    refs = reference(curves, continuous)
    low, high = -np.ones(len(curves)), np.ones(len(curves))
    for _ in range(50):
        mid = (low+high)/2
        ok, _, _ = intersections(curves, refs, mid)
        high = np.where(ok,mid,high)
        low = np.where(ok,low,mid)
    ok, lo, hi = intersections(curves, refs, high)
    check(ok.all(), "bad upper bracket")
    witness = (lo+hi)/2
    excess = risk(curves,witness[:,None])-refs
    check(np.max(np.abs(excess.max(axis=-1)-high)) < 1e-12, "attainment")
    passes, left, right = intersections(curves,refs,LIMIT)
    return high, witness, passes, left, right, excess


def good(p, y):
    return np.where(y, p > .5+1e-12, p < .5-1e-12)


def grid_hits(p, difference, y, task):
    """Grid at exactly integer multiples of 1/1000. Keep ties as misses."""
    n = np.bincount(task)
    check((n>0).all() and len(p) == len(task) == len(y), "incomplete task")
    rows = 1/(n[task]*len(n))
    first = np.broadcast_to(good(p, y)[:,None], difference.shape)
    last = good(p[:,None]+difference, y[:,None])
    i,j = np.nonzero(first != last)
    start = first[i,j]
    lo,hi = np.zeros(len(i),dtype=int), np.full(len(i),len(GRID)-1,dtype=int)
    for _ in range(10):
        mid = (lo+hi)//2
        same = good(p[i]+difference[i,j]*GRID[mid],y[i]) == start
        lo,hi = np.where(same,mid,lo), np.where(same,hi,mid)
    check((hi-lo == 1).all(), "grid bisection")
    jumps = np.zeros((difference.shape[1],len(GRID)))
    jumps[:,0] = rows @ first
    np.add.at(jumps, (j,hi), rows[i]*np.where(start,-1,1))
    values = jumps.cumsum(axis=1)
    for k in (0,250,500,750,1000):
        direct = rows @ good(p[:,None]+GRID[k]*difference, y[:,None])
        check(np.allclose(direct, values[:,k], rtol=0, atol=1e-12), "hit grid")
    return values


def grid_decision(curves, hits):
    # Examples x nine cells x grid. Use the same three references by cell.
    losses = risk(curves[...,None,:], GRID)
    target = reference(curves,False)
    loss_slack = (losses - target[...,None]).max(axis=1)
    floor = hits[..., [0,500,1000]].max(axis=-1)
    hit_slack = (floor[...,None]-hits).max(axis=1)
    return loss_slack, hit_slack
