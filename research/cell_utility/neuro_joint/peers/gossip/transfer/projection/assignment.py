"""Membership is a function of public randomness, position and local prior only."""
from functools import lru_cache

import numpy as np

from ..compact.fields import D, N, bucket, quantized
from ..selector import check


G, BITS, MAXIMUM = 8, 6, 63
RULES = ("folded", "plain", "iid", "balanced")
SEEDS = tuple(range(2412290, 2412322))
SCHEDULE = tuple((rule, seed) for seed in SEEDS for rule in RULES) + (("fixed", 0),)


@lru_cache(maxsize=16)
def projections(seed):
    rng = np.random.default_rng(seed)
    return rng.standard_normal((3, D)), rng.uniform(0, 2, 3)


@lru_cache(maxsize=16)
def positions(rule, seed):
    rng = np.random.default_rng(seed)
    if rule == "iid":
        return rng.integers(G, size=N)
    check(rule == "balanced", "position rule")
    return rng.permutation(np.repeat(np.arange(G), N // G))


def assign(rule, seed, i, p):
    check(0 <= i < N, "tree position")
    if rule in ("iid", "balanced"):
        return int(positions(rule, seed)[i])
    if rule == "fixed":
        return bucket(p, G)
    check(rule in ("folded", "plain") and p.shape == (D,), "projection")
    normals, offsets = projections(seed)
    projected = normals @ (p - .5)
    if rule == "folded":
        bits = np.floor((projected + offsets)/2).astype(np.int64) % 2
    else:
        bits = projected >= 0
    return int(bits @ np.array([1, 2, 4]))


def own_row(p, group):
    check(0 <= group < G, "bucket")
    result = np.zeros((G, D + 1), dtype=np.int64)
    result[group, 0] = 1
    result[group, 1:] = quantized(p, BITS)
    return result


def neighbors(own, table):
    count = table[:, 0] - own[:, 0]
    check((count >= 0).all() and count.sum() == N - 1, "self count")
    delta = table[:, :1] * table[:, 1:] - own[:, 1:]
    active = count > 0
    means = delta[active] / (MAXIMUM * count[active, None])
    return count[active], np.clip(means, 0., 1.)
