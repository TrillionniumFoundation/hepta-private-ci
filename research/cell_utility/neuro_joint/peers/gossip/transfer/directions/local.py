"""Receiver-only mixture fits. Finer local evidence never leaves the receiver."""
from typing import NamedTuple

import numpy as np

from ..overlap.solve import constrained
from ..selector import RIDGE, check
from .reduce import DOWN, GROUPS, N, UP, pooled


class Fit(NamedTuple):
    prior: np.ndarray
    value: float
    gap: float
    steps: int


def fit(local, mass, means):
    p, u, b = local
    k = len(mass)
    d = means - p
    g = d @ u
    h = (d * b) @ d.T + np.diag(RIDGE / mass)
    c = np.vstack((-np.eye(k), np.ones(k)))
    rhs = np.zeros(k + 1)
    rhs[-1] = 1.
    a, gap, steps = constrained(g, h, c, rhs)
    check(np.all(a >= -1e-10) and a.sum() <= 1 + 1e-10, "infeasible mixture")
    output = p + a @ d
    check(np.all((output >= -1e-10) & (output <= 1 + 1e-10)), "invalid posterior")
    return Fit(output, float(a @ (2*g - h @ a)), gap, steps)


def candidates(local, group, table):
    check(0 <= group < GROUPS, "invalid cluster")
    counts = table.counts.copy()
    sums = table.values * counts[:, None] / DOWN
    counts[group] -= 1
    sums[group] -= np.rint(local[0]*UP)/UP
    active = counts > 0
    check(counts.sum() == N-1 and (counts >= 0).all(), "missing self")
    return counts[active], np.clip(sums[active] / counts[active, None], 0., 1.)


def baselines(local, own_counts, global_counts):
    aggregate = pooled(global_counts)
    peer = pooled(global_counts - own_counts)
    result = fit(local, np.array([N-1]), peer[None, :])
    return np.stack([aggregate, result.prior])


def readout(item, own_counts, group, table):
    if table.counts is None:
        return baselines(item, own_counts, table.values)
    result = fit(item, *candidates(item, group, table))
    return result.prior[None, :]
