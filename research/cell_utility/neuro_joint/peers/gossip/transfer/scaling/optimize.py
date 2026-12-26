"""Receiver-only quadratic optimization and a certificate against all senders."""
from dataclasses import dataclass

import numpy as np

from ..selector import K, RIDGE, capped, check
from .sketch import candidates


@dataclass(frozen=True)
class Solution:
    prior: np.ndarray
    value: float
    gap: float
    steps: int
    bound: float


def upper(a, derivative):
    return 2 * (max(0., float(derivative.max())) - float(a @ derivative))


def solve(g, h):
    # Accelerated projected gradient on a strongly convex quadratic. The exit
    # condition certifies the returned point independently of the acceleration.
    eigen = np.linalg.eigvalsh(h)
    low, high = np.sqrt(eigen[0]), np.sqrt(eigen[-1])
    momentum = (high - low) / (high + low)
    a = y = np.zeros_like(g)
    for steps in range(100001):
        gap = upper(a, g - h @ a)
        if gap < 1e-11:
            check((a >= 0).all() and a.sum() <= 1 + 1e-12 and gap >= -1e-12,
                  "infeasible optimum")
            return a, max(0., gap), steps
        nxt = capped(y + (g - h @ y) / eigen[-1])
        y = nxt + momentum * (nxt - a)
        a = nxt
    raise ValueError("iteration cap")


def fit_weights(local, m, mu, radius=None, ridge=RIDGE):
    p, u, b = local
    if not len(m):
        return Solution(p.copy(), 0., 0., 0, 0.)
    d = mu - p
    penalty = ridge / m
    g = d @ u
    h = (d * b) @ d.T
    h.flat[::len(m) + 1] += penalty
    a, gap, steps = solve(g, h)
    v = a @ d
    value = 2 * (u @ v) - (b @ (v * v)) - (a @ (a * penalty))
    check(value >= -1e-10 and np.all((p + v >= -1e-12) & (p + v <= 1 + 1e-12)), "posterior")
    bound = gap
    if radius is not None:
        residual = u - b * v
        peer = d @ residual + radius @ np.abs(residual) - a * penalty
        current = v @ residual - a @ (a * penalty)
        bound = 2 * (max(0., float(peer.max())) - current)
        check(bound >= gap - 1e-12, "invalid radius bound")
    return Solution(p + v, float(value), gap, steps, max(0., float(bound)))


def full(locals_, ridge=RIDGE):
    # Sequential explicit all-peer reference. Never materialize n Gram matrices.
    p = np.stack([item[0] for item in locals_])
    m = np.ones(len(p) - 1, dtype=np.int64)
    return [fit_weights(item, m, np.delete(p, i, axis=0), ridge=ridge)
            for i, item in enumerate(locals_)]


def grouped(locals_, q, bits, totals, own):
    check(q.shape == (len(locals_), K) and own.shape == (len(locals_),), "receiver count")
    return [fit_weights(item, *candidates(totals, own[i], q[i], bits))
            for i, item in enumerate(locals_)]


def summary(results, reference):
    observed = np.array([x.value - y.value for x, y in zip(reference, results, strict=True)])
    limit = np.array([y.bound for y in results])
    # A feasible full reference lower bounds the true optimum. Its own
    # linearization gap gives an independent upper bound.
    check((observed <= limit + 1e-12).all(), "certificate violation")
    return dict(max_gap=max(x.gap for x in results),
                median_steps=float(np.median([x.steps for x in results])),
                max_steps=max(x.steps for x in results),
                max_prior_error=max(float(np.max(np.abs(x.prior - y.prior)))
                                    for x, y in zip(reference, results, strict=True)),
                objective_difference=dict(min=float(observed.min()),
                                          mean=float(observed.mean()), max=float(observed.max())),
                max_certificate=float(limit.max()), mean_certificate=float(limit.mean()))
