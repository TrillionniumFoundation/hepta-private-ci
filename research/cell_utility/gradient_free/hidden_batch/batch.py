"""Choose the least admissible number of removals without changing any surviving code."""
from functools import lru_cache
from itertools import product

import numpy as np


def mapping(c):
    if sum(c) < 8:
        return (-1,)*3
    best = c.index(max(c))
    return tuple(j if c[j] >= 8 else best for j in range(3))


def legal(c, t, v):
    before = mapping(c)
    after = mapping(tuple(x-y for x, y in zip(c, v, strict=True)))
    return (before[t] >= 0 and v[t] and sum(v) >= 8 and
            all(0 <= v[j] <= c[j] and (not v[j] or before[j] == before[t])
                and (v[j] == c[j] or before[j] == after[j]) for j in range(3)))


@lru_cache(maxsize=8192)
def choose(c, t):
    if (len(c) != 3 or min(c) < 0 or sum(c) < 8 or t not in (0, 1, 2)
            or c[t] < 1 or not all(type(v) is int for v in c)):
        raise ValueError("ineligible request")
    mask = mapping(c)
    m = c.index(max(c))
    g = mask[t]
    total = sum(size for j, size in enumerate(c) if mask[j] == g)
    if total < 16:
        take = [size if mask[j] == g else 0 for j, size in enumerate(c)]
    elif g != m:
        take = [8 if j == g else 0 for j in range(3)]
    elif any(c[j] >= 8 for j in range(3) if j != m):
        take = [size if size < 8 else 0 for size in c]
        take[m] = 8-sum(take)
    else:
        # The only effective group. Reserve the requested row and preserve the winning index.
        take = [0]*3
        take[m] = max(int(t == m), 8-(sum(c)-c[m]))
        left = c[m]-take[m]
        for j in range(3):
            if j != m:
                take[j] = max(int(t == j), c[j]-left+int(j < m))
        for j in range(3):
            if j != m:
                take[j] += min(8-sum(take), c[j]-take[j])
    chosen = tuple(take)
    if not legal(c, t, chosen) or sum(chosen) != (total if total < 16 else 8):
        raise ArithmeticError("invalid structural exclusion")
    return chosen


def oracle(c, t):
    """Small-case exhaustive integer search, including filters for all surviving codes."""
    def expand(values):
        if sum(values) < 8:
            return [-1]*3
        largest = min(range(3), key=lambda i: (-values[i], i))
        return [largest if n <= 7 else j for j, n in enumerate(values)]

    before = expand(c)
    for size in range(8, min(15, sum(c))+1):
        for first in range(min(c[0], size)+1):
            for second in range(min(c[1], size-first)+1):
                v = (first, second, size-first-second)
                if v[2] > c[2] or not v[t]:
                    continue
                if any(v[j] and before[j] != before[t] for j in range(3)):
                    continue
                after = expand([c[j]-v[j] for j in range(3)])
                if all(v[j] == c[j] or after[j] == before[j] for j in range(3)):
                    return size
    return None


def small_cases(limit=16):
    n = 0
    maximum = 0
    for c in product(range(limit+1), repeat=3):
        if sum(c) < 8:
            continue
        for t in range(3):
            if c[t] > 0:
                total = sum(choose(c, t))
                n += 1
                if total != oracle(c, t):
                    return dict(passed=False, count=n, first_failure=[*c, t])
                maximum = max(maximum, total)
    return dict(passed=True, count=n, maximum=maximum, limit=limit)


def support(raw, labels, owners):
    """All first requests by count-symmetric cells, weighted by actual eligible rows."""
    keys = owners+labels*4
    cells = np.bincount(keys*3+raw, minlength=120).reshape(40, 3)
    hist = np.zeros(16, int)
    exercised = 0
    for row in cells:
        c = tuple(row.tolist())
        if sum(c) < 8:
            continue
        for t in range(3):
            if c[t]:
                hist[sum(choose(c, t))] += c[t]
                exercised += 1
    return dict(histogram=hist[8:].tolist(), rows=int(hist.sum()), count_classes=exercised)


def sequence(raw, labels):
    """Local owner order. No row identifiers leave the owner."""
    available = np.bincount(labels, minlength=10)[labels] >= 8
    left = available.copy()
    result = []
    while left.any():
        target = np.flatnonzero(left)[0]
        domain = np.flatnonzero(left & (labels == labels[target]))
        c = tuple(np.bincount(raw[domain], minlength=3).tolist())
        take = choose(c, int(raw[target]))
        drop = np.concatenate([domain[raw[domain] == j][:count] for j, count in enumerate(take)])
        if target not in drop or len(drop) != len(np.unique(drop)):
            raise ArithmeticError("wrong request")
        left[drop] = False
        result.append(drop)
    if sum(map(len, result)) != int(available.sum()):
        raise ArithmeticError("incomplete history")
    return result


def checkpoints(sequence):
    ends = np.cumsum(list(map(len, sequence)))
    half = int(np.searchsorted(ends, ends[-1]/2))+1
    positions = (0, 1, 2, half, len(sequence))
    if len(set(positions)) != 5:
        raise ValueError("fixture too small")
    return positions
