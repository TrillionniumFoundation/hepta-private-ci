"""Exact grid argmax events from a finite-precision affine score model."""
from collections import Counter, defaultdict
from fractions import Fraction
import math
import numpy as np

UNIT = 1 << 14
SCALE = 1 << 28


def weights(study, rows):
    """Integers with a common denominator, equal components, tasks and within-task rows."""
    sizes = Counter(r.source for r in rows)
    groups = Counter(study.cluster[k] for k in sizes)
    denoms = [len(groups)*groups[study.cluster[r.source]]*sizes[r.source] for r in rows]
    common = math.lcm(*denoms)
    result = [common//v for v in denoms]
    if sum(result) != common:
        raise ValueError("weights")
    return result


def bounds(intercept, slope, goal, high, unit=UNIT, scale=SCALE):
    if (intercept.shape != slope.shape or intercept.ndim != 2 or not len(intercept)
            or goal.shape != (len(intercept),) or goal.dtype.kind not in "iu"
            or np.any(goal < 0) or np.any(goal >= intercept.shape[1]) or high <= 0 or unit < 1):
        raise ValueError("shape or domain")
    values = [np.rint(a*scale) for a in (intercept, slope)]
    if any(not np.isfinite(z).all() or np.abs(z).max() >= (1 << 60)//(unit+high) for z in values):
        raise ValueError("unsafe line coefficient")
    b, v = (a.astype(np.int64) for a in values)
    choose = np.arange(len(b)), goal
    gap = b[choose][:, None]-b
    g = v[choose][:, None]-v
    # Target must beat every earlier index strictly. Other comparisons allow equality.
    rhs = (np.arange(b.shape[1]) < goal[:, None]).astype(np.int64)-gap*unit
    lower = -np.floor_divide(-rhs, np.maximum(1, g))
    upper = np.floor_divide(rhs, np.minimum(-1, g))
    lo = np.maximum(0, np.where(g > 0, lower, 0).max(axis=1))
    hi = np.minimum(high, np.where(g < 0, upper, high).min(axis=1))
    hi[np.any((g == 0) & (rhs > 0), axis=1)] = -1
    return lo, hi


def pick(c, old, mass, high, default, limit):
    """All scores and counts constant between events. Keep the closest preferred point."""
    if len(mass) != len(c[0]) or min(mass) < 0 or not sum(mass):
        raise ValueError("weights")
    events = defaultdict(lambda: [0, 0])
    events[0]
    events[high+1]
    for axis, (lower, upper) in enumerate((c, old)):
        for i, (lo, hi) in enumerate(zip(lower.tolist(), upper.tolist(), strict=True)):
            if lo <= hi:
                weight = mass[i] if axis == 0 else 1
                events[lo][axis] += weight
                events[hi+1][axis] -= weight
    starts = sorted(events)
    best = None
    correct, matches = 0, 0
    allowed = 0
    for left, end in zip(starts, starts[1:]):
        dc, dm = events[left]
        correct += dc
        matches += dm
        changes = len(old[0])-matches
        if changes <= limit:
            allowed += end-left
            point = min(max(default, left), end-1)
            key = (-correct, changes, abs(point-default), point)
            if best is None or key < best:
                best = key
    if best is None:
        return None
    return dict(grid=best[-1], fraction=str(Fraction(-best[0], sum(mass))), changed=best[1],
                eligible=allowed, segments=len(starts)-1)


def contrast(a, u, z, p, reg):
    """D(t) = left + t*right. Factor the common SPD matrix only once."""
    c = u[:-1]-u[-1]
    y = np.eye(len(u))[a.y]
    xy = a.x.T @ (y[:, :-1]-y[:, -1:])/len(y)
    xh = a.x.T @ (a.h @ c.T)/len(y)
    g = a.x.T @ a.x/len(y)
    penalty = reg*np.trace(g)/len(g)
    if p:
        g += p*(z.T @ z)/len(z)
    pair = np.linalg.solve(g + penalty*np.eye(len(g)), np.c_[-xh, xy])
    right_inverse = np.linalg.solve(c @ c.T, c)
    return tuple(v @ right_inverse for v in np.hsplit(pair, 2))


def scan(model, a, u, old, mass, base, change, high, default):
    def domain(batch, vectors, goal):
        b = (batch.h+batch.x @ base) @ vectors.T
        v = (batch.x @ change) @ vectors.T
        return bounds(b, v, goal, high)
    reference = (old.h @ model.unembed.T).argmax(1)
    before = domain(old, model.unembed, reference)
    cal = domain(a, u, a.y)
    return pick(cal, before, mass, high, default, len(old.x)//20)


def matched_objective(a, z, t, p, reg, optimal, steps=64):
    """Fixed-step descent and conjugate gradients using the same quadratic as the write."""
    x = a.x
    g = x.T @ x/len(x)
    left = g + p*(z.T @ z)/len(z) + reg*np.trace(g)/len(g)*np.eye(len(g))
    right = x.T @ t/len(x)
    eig = np.linalg.eigvalsh(left)
    if eig[0] <= 0:
        raise ValueError("not SPD")

    def info(d):
        error = d-optimal
        return dict(objective_gap=float(np.sum(error*(left @ error))),
                    gradient=float(2*np.linalg.norm(left @ d-right)),
                    distance=float(np.linalg.norm(error)))

    def half_gradient(d):
        return x.T @ (x @ d-t)/len(x) + p*z.T @ (z @ d)/len(z) + reg*np.trace(g)/len(g)*d

    gd = np.zeros_like(optimal)
    cg = gd.copy()
    r = right.copy()
    direction = r.copy()
    count = 0
    for _ in range(steps):
        gd -= half_gradient(gd)/eig[-1]
        if np.linalg.norm(r) <= 1.e-13*np.linalg.norm(right):
            continue
        ap = left @ direction
        sq = np.vdot(r, r)
        step = sq/np.vdot(direction, ap)
        cg += step*direction
        r -= step*ap
        direction = r + (np.vdot(r, r)/sq)*direction
        count += 1
    report = dict(condition=float(eig[-1]/eig[0]), direct=info(optimal),
                  descent=info(gd), conjugate=info(cg), cg_steps=count)
    return report, gd, cg
