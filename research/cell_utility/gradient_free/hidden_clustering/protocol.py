"""Commands carried under HELLO with distinct step numbers. Fixed little-endian arrays."""
from hashlib import sha256
from struct import Struct

import numpy as np

from ..hidden_fit import projection as p

START, SET_TOTAL, SELECT, RANK, LLOYD, FINAL = range(10, 16)
METHODS = ("exact", "restricted", "static", "short", "sparse", "sync_bp", "local_bp")
RULES = METHODS[:3]
BP = METHODS[-2:]
SEED_DIRECTIONS = 17000
THRESHOLD = 8
V = 96
K, M = 10, 3
U = Struct("!I")
I4 = np.dtype("<i4")


def rule(method):
    return "restricted" if method in ("short", "sparse") else method


def dirs(seed):
    z = np.random.default_rng(seed+SEED_DIRECTIONS).normal(size=(K*M, V))
    return p.unit(z).reshape(K, M, V)


def signs(rng):
    used = []
    while len(used) < 8:
        split = np.full(K, -1, np.int8)
        split[rng.choice(K, 5, replace=False)] = 1
        key = tuple(split*split[0])
        if key not in used:
            used.append(key)
    return np.ascontiguousarray(np.array(used).T)


def public_signs(seed):
    rng = np.random.default_rng(seed)
    for _ in range(K):
        rng.integers(2**30)
    return signs(rng)


def commitment(member):
    return sha256(member.astype(np.uint8).tobytes()).digest()


def i4(array):
    return np.asarray(array, dtype=I4).tobytes()
