"""Fit hidden preactivations from label constraints, without a gradient through tanh."""
from time import perf_counter_ns

import numpy as np
from scipy.linalg import cho_factor, cho_solve

import hybrid as h

ROUNDS = (0, 8, 24, 48)
SCALES = (.35, .75, 1.5)


def elapsed(start):
    return (perf_counter_ns()-start)/1e6


def unit(rows):
    norms = np.linalg.norm(rows, axis=1, keepdims=True)
    return rows/np.where(norms > 0., norms, 1.)


def spheres(rows, rng):
    """Three centers per domain, initialized with farthest angular coverage."""
    if len(rows) < 3:
        raise ValueError("too few rows")
    points = unit(rows)
    starts = [int(rng.integers(len(rows)))]
    while len(starts) < 3:
        nearest = np.max(points @ points[starts].T, axis=1)
        nearest[starts] = np.inf
        starts.append(int(np.argmin(nearest)))
    centers = points[starts]
    previous = None
    for _ in range(8):
        similarity = points @ centers.T
        member = similarity.argmax(axis=1)
        count = np.bincount(member, minlength=3)
        for empty in np.flatnonzero(count == 0):
            # Degenerate ties: move a least-aligned example out of a non-singleton group.
            eligible = np.flatnonzero(count[member] > 1)
            move = eligible[np.argmin(similarity[eligible, member[eligible]])]
            count[member[move]] -= 1
            member[move] = empty
            count[empty] += 1
        if previous is not None and np.array_equal(previous, member):
            break
        centers = unit(np.vstack([points[member == j].mean(axis=0) for j in range(3)]))
        previous = member
    return member


def codes(x, y, seed):
    """Global domain, local detector with ignored siblings, and balanced domain signs."""
    if (x.ndim != 2 or y.shape != (len(x), 10) or not np.all(x[:, -1] == 1.)
            or not np.isfinite(x).all() or not np.isin(y, [0., 1.]).all()
            or not np.all(y.sum(axis=1) == 1.)):
        raise ValueError("invalid domain data")
    rng = np.random.default_rng(seed)
    sign = np.full((len(x), 48), -1.)
    sign[:, :10] = 2.*y-1.
    domains = y.argmax(axis=1)
    sizes = []
    for domain in range(10):
        ids = np.flatnonzero(domains == domain)
        member = spheres(x[ids, :-1], rng)
        sizes.extend(np.bincount(member, minlength=3).tolist())
        start = 10+domain*3
        sign[ids, start:start+3] = 0.
        sign[ids, start+member] = 1.
    used = set()
    while len(used) < 8:
        split = np.full(10, -1.)
        split[rng.choice(10, 5, replace=False)] = 1.
        split *= split[0]
        key = tuple(split)
        if key not in used:
            sign[:, 40+len(used)] = split[domains]
            used.add(key)
    return sign, sizes


def bounds(sign):
    return np.where(sign > 0., 1., -np.inf), np.where(sign < 0., -1., np.inf)


def train(x, y, seed):
    start = perf_counter_ns()
    sign, sizes = codes(x, y, seed)
    lo, hi = bounds(sign)
    gram = x.T @ x+np.eye(x.shape[1])
    factor = cho_factor(gram, lower=True)
    setup_ms = elapsed(start)
    current = sign
    best, selected, model = np.inf, None, None
    profile, candidates = [], []
    selection_ms = 0.
    for step in range(ROUNDS[-1]+1):
        b = cho_solve(factor, x.T @ current)
        pre = x @ b
        current = np.clip(pre, lo, hi)
        value = float((np.sum((current-pre)**2)+np.sum(b*b))/(2*len(x)))
        if not np.isfinite(value) or (profile and value > profile[-1]+1e-11):
            raise ArithmeticError("projection surrogate increased")
        profile.append(value)
        if step not in ROUNDS:
            continue
        mark = perf_counter_ns()
        for scale in SCALES:
            adjusted = scale*b
            z = h.hidden(x, adjusted)
            w = h.readout(z, y)
            fit = h.loss(z, y, adjusted, w)
            if not np.isfinite(fit):
                raise ArithmeticError("invalid endpoint objective")
            if fit < best:
                best, selected, model = fit, len(candidates), (adjusted, w)
            candidates.append(dict(step=step, scale=scale, loss=fit))
        selection_ms += elapsed(mark)
    return model, dict(profile=profile, candidates=candidates, selected=selected,
                       min_cluster=min(sizes), max_cluster=max(sizes), setup_ms=setup_ms,
                       selection_ms=selection_ms)
