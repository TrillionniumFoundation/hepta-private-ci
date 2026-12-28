"""Exact task arithmetic, ideal-noise parameters and a deterministic simulator only."""
from fractions import Fraction
from math import ceil

import numpy as np

from ..formation.choose import BOUNDARY, K, N


SCALE = 65535
BUDGETS = (1 / 8, 1, 4, 16, 64, 256)
DRAWS = 4096


def task_loss(x, y, cap):
    if cap not in (3, 6) or x.shape != (len(y), K) or y.shape != (len(x),):
        raise ValueError("fixed task shape or clipping radius")
    if not np.isin(x, [0., .5, 1.]).all() or not np.isin(y, [0, 1]).all():
        raise ValueError("ternary forecasts and binary labels")
    if len(y):
        twice = (2 * x).astype(np.int64) - 2 * y.astype(np.int64)[:, None]
        centered = (twice**2).sum(axis=0) - 2 * len(y)
        denom = 4 * len(y)
    else:
        centered, denom = [-1] * K, 2  # task vector zero before clipping
    size = sum(abs(int(a)) for a in centered)
    clipped = size > cap * denom
    factor = Fraction(cap, size) if clipped else Fraction(1, denom)
    return [Fraction(1, 2) + int(d) * factor for d in centered], clipped


def query(tasks, cap):
    if len(tasks) != BOUNDARY:
        raise ValueError("fixed prefix")
    accum = [[Fraction() for _ in range(K)] for _ in range(N)]
    trimmed = 0
    for batch in tasks:
        if len(batch) != N:
            raise ValueError("fixed slots")
        for j, (x, y) in enumerate(batch):
            values, clipped = task_loss(x, y, cap)
            trimmed += clipped
            for k in range(K):
                accum[j][k] += values[k]
    integer = [[round(value * SCALE / BOUNDARY) for value in row] for row in accum]
    return np.array(integer, dtype=np.int64), int(trimmed)


def sensitivity(cap):
    if cap not in (3, 6):
        raise ValueError("clipping radius")
    return ceil(Fraction(2 * cap * SCALE, BOUNDARY)) + K


def simulate(query_int, cap, epsilon, repeats, draws=DRAWS):
    """Reproducible public replay. Public seeds do not protect private releases."""
    if epsilon not in BUDGETS or repeats not in (1, 2):
        raise ValueError("unregistered release")
    rng = np.random.default_rng([2412267, cap, BUDGETS.index(epsilon), repeats])
    e = Fraction(epsilon) / repeats
    success = float(e / (sensitivity(cap) + e))
    shape = draws, repeats, N, K
    noise = rng.geometric(success, size=shape) - rng.geometric(success, size=shape)
    return np.clip(query_int + noise, 0, SCALE).astype("<u2")


def merge(packets):
    if packets.ndim != 4 or packets.shape[1:] not in ((1, N, K), (2, N, K)):
        raise ValueError("packet groups")
    if packets.dtype != np.dtype("<u2"):
        raise ValueError("24-byte uint16 packets")
    return np.rint(packets.mean(axis=1)).astype("<u2")
