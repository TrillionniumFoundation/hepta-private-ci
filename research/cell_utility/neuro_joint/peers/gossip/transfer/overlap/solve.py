"""Whitened moment solver. Uses no peer vectors or other validation targets."""
from dataclasses import dataclass

import numpy as np

from ..selector import RIDGE, check
from .schema import N, design


def constrained(g, h, c, d):
    """Primal active-set iterations from v=0, with a separate dual certificate."""
    v = np.zeros_like(g)
    active = []
    k = len(g)
    for iteration in range(256):
        if active:
            rows = c[active]
            kkt = np.block([[h, rows.T], [rows, np.zeros((len(active), len(active)))]])
            answer = np.linalg.solve(kkt, np.concatenate((g, d[active])))
            target, prices = answer[:k], answer[k:]
        else:
            target = np.linalg.solve(h, g)
            prices = np.empty(0)
        violation = c @ target - d
        if violation.max() > 1e-11:
            movement = target - v
            speed = c @ movement
            options = np.flatnonzero((violation > 1e-11) & (speed > 0))
            check(len(options) > 0, "inconsistent blocker")
            t = np.maximum(0., (d[options] - c[options] @ v) / speed[options])
            first = int(t.argmin())
            index = int(options[first])
            check(index not in active and len(active) < k, "dependent blocker")
            v = v + t[first] * movement
            active.append(index)
            continue
        v = target
        if len(active) and prices.min() < -1e-12:
            active.pop(int(prices.argmin()))
            continue
        dual = np.zeros(len(d))
        dual[active] = np.maximum(0., prices)
        residual = g - h @ v - c.T @ dual
        slack = d - c @ v
        # The absolute slack term also covers tiny feasibility residuals.
        gap = 2 * dual @ np.abs(slack) + residual @ np.linalg.solve(h, residual)
        check(slack.min() >= -1e-10 and 0 <= gap <= 1e-9, "primal-dual certificate")
        return v, float(gap), iteration
    raise ValueError("active set failed to converge")


@dataclass(frozen=True)
class Basis:
    live: np.ndarray
    hist: np.ndarray
    features: np.ndarray
    u: np.ndarray
    inverse: np.ndarray
    condition: float


def basis(r, histogram):
    check(histogram.sum() == N - 1 and (histogram >= 0).all(), "wrong receiver histogram")
    live = histogram > 0
    counts = histogram[live]
    features = design(r)[live]
    w = np.sqrt(counts[:, None]) * features
    u, s, vt = np.linalg.svd(w, full_matrices=False)
    retain = s > 1e-10
    u, s, vt = u[:, retain], s[retain], vt[retain]
    check(np.max(np.abs((u * s) @ vt - w)) < 1e-10, "rank truncation")
    return Basis(live, counts, features, u, vt / s[:, None], float(s[0]/s[-1]))


@dataclass(frozen=True)
class Readout:
    prior: np.ndarray
    value: float
    weights: np.ndarray
    raw: np.ndarray
    gap: float
    iterations: int
    negative: float
    mass: float
    clipped: int


def fit(local, z, moments):
    p, u, b = local
    # For exact moments this is the action of D' on orthonormal columns.
    centered = moments - (z.hist @ z.features)[:, None] * p
    directions = z.inverse @ centered
    g = directions @ u
    h = (directions * b) @ directions.T + RIDGE * np.eye(len(g))
    root = np.sqrt(z.hist)
    c = np.vstack((-z.u, root @ z.u))
    d = np.zeros(len(c))
    d[-1] = 1.
    convex = constrained(g, h, c, d)
    signed = np.linalg.solve(h, g), 0., 0

    def output(solution):
        v, gap, steps = solution
        raw = p + v @ directions
        prior = np.clip(raw, 0., 1.)
        diff = prior - p
        value = 2 * (u @ diff) - b @ (diff**2) - RIDGE * (v @ v)
        weights = np.zeros(len(z.live))
        weights[z.live] = row = (z.u @ v) / root
        negative = float(z.hist @ np.maximum(0., -row))
        mass = float(z.hist @ row)
        clipped = int(((raw < -1e-12) | (raw > 1 + 1e-12)).sum())
        check(np.abs(z.hist @ (row**2) - v @ v) < 1e-10, "squared norm")
        return Readout(prior, float(value), weights, raw, gap, steps, negative, mass, clipped)
    yes, no = output(convex), output(signed)
    check(yes.negative <= 1e-10 and yes.mass <= 1 + 1e-10, "convex mixture")
    return yes, no
