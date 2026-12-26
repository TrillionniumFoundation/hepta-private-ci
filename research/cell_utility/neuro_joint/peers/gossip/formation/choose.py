"""The selector's only input is an ordered set of eight 24-byte loss packets."""
from itertools import permutations
from math import fsum

import numpy as np


N, K, BOUNDARY, STOP = 8, 12, 57, 114
SERVICE = N + 1
NONE = bytes((255, 255))


def pack(loss):
    if loss.shape != (K,) or not ((0 <= loss) & (loss <= BOUNDARY)).all():
        raise ValueError("prefix loss")
    return np.rint(loss / BOUNDARY * 65535).astype("<u2").tobytes()


def choose(packets):
    if len(packets) != N or any(type(p) is not bytes or len(p) != K * 2 for p in packets):
        raise ValueError("telemetry")
    if len(set(packets)) != N:
        return None, {"distinct": len(set(packets))}
    index = sorted(range(N), key=lambda i: packets[i])
    mean = np.stack([np.frombuffer(packets[i], dtype="<u2") for i in index]) / 65535.
    q = np.exp(-.5 * BOUNDARY * mean)
    prior = q / q.sum(axis=1, keepdims=True)
    cost = np.zeros((N, N))
    for i in range(N):
        for j in range(i):
            cost[i, j] = cost[j, i] = (mean[i] - mean[j]) @ (prior[j] - prior[i])
    if cost.min() < -1e-12:
        raise ValueError("invalid transfer loss")
    evaluated = []
    for order in permutations(range(1, N)):
        if order[0] < order[-1]:
            path = (0, *order)
            value = fsum(cost[path[k - 1], path[k]] for k in range(N))
            evaluated.append((value, path))
    evaluated.sort()
    value, selected = evaluated[0]
    return tuple(index[i] for i in selected), dict(
        distinct=N, edges=28, cycles=len(evaluated), cost=value,
        next_gap=evaluated[1][0] - value, median=float(np.median([p[0] for p in evaluated])))


def assignment(ring, me):
    if ring is None:
        return NONE
    j = ring.index(me)
    return bytes(sorted((ring[j - 1], ring[(j + 1) % N])))


def fires(tick, dense):
    slots = 7 if dense else 24
    return tick >= BOUNDARY and any(tick == BOUNDARY + k * 56 // slots for k in range(slots))
