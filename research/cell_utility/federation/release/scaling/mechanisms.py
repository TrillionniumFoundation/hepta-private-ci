"""One final marginal, with the full public observation schedule charged."""
from math import sqrt

import numpy as np

from prefix import Q
from student.retail import check

from ..schedules import EPS, EXPIRE, REPEATS, bound, distance
from .population import features

METHODS = ("moments", "direct")
PENALTIES = (1 / 32, 1 / 2)
MESSAGES = (1, EXPIRE + 1)


def sensitivity(method, penalty, n, releases, copies=1):
    check(n >= 1 and releases in MESSAGES and penalty > 0 and method in METHODS and copies >= 1,
          "invalid population")
    numerator = sqrt(2) if method == "moments" else (1 + 1 / (2 * sqrt(penalty))) / penalty
    # The same donor is one privacy unit even when all of its rows are replayed.
    inv_sq = sum((copies / (copies * (n + j)))**2 for j in range(releases))
    return numerator * sqrt(inv_sq)


def logical_bytes(method, width, releases):
    p = width + 1
    count = p * 8 + (p * (p + 1) // 2 if method == "moments" else 0)
    return 3 * count * 8 * releases


def clean(g, b, penalty):
    return np.linalg.solve(g + np.eye(g.shape[-1]) * penalty, b)


def latest(g, b, exact, penalty, method, sigma, rng):
    if method == "direct":
        return exact + rng.normal(0, sigma, exact.shape)
    check(method == "moments", "unregistered method")
    tri = np.triu_indices(g.shape[-1])
    z = rng.normal(0, sigma, (3, len(tri[0]) + b.shape[1] * b.shape[2]))
    noisy = g.copy()
    noisy[:, tri[0], tri[1]] += z[:, :len(tri[0])]
    noisy[:, tri[1], tri[0]] = noisy[:, tri[0], tri[1]]
    rhs = b + z[:, len(tri[0]):].reshape(b.shape)
    eigen, u = np.linalg.eigh(noisy)
    return u @ ((u.swapaxes(1, 2) @ rhs) / (np.maximum(eigen, 0)[:, :, None] + penalty))


def encode(w, width):
    rows = w.swapaxes(1, 2)
    multiplier = np.maximum(1., np.abs(rows).sum(axis=2).max(axis=1) / 7.9)
    scaled = np.rint(rows * (Q / multiplier[:, None, None])).astype(np.int64)
    check(np.all(np.abs(scaled).sum(axis=2) <= 8 * Q), "logit range")
    expanded = np.zeros((3, 8, 65), dtype=np.int64)
    expanded[:, :, features(width)] = scaled
    return expanded, int((multiplier > 1).sum())


def hypothetical(grid):
    # Both mechanisms and lambda choices have independent draws in this study.
    joint = sqrt(sum(REPEATS * distance(item["epsilon"])**2 for item in grid))
    return dict(all_transcripts_epsilon=bound(joint),
                per_cell_epsilon_for_32={str(eps): bound(distance(eps) * sqrt(REPEATS)) for eps in EPS})
