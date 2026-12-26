"""Exact integer distribution of a finite segment cut from a uniform rolling clock."""

import math

import numpy as np

FULL = np.array(
    [
        [0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0, 0, 2, 0, 0, 0, 2],
        [0, 0, 1, 0, 1, 0, 0, 0, 2, 0, 0, 0, 2, 0, 0, 0, 2],
    ],
    dtype=np.uint8,
)
TAIL = np.array([0, 0, 1, 0, 1, 0, 1, 0, 0], dtype=np.uint8)


def intervals(n, p, period):
    if not 0 < p < period or math.gcd(p, period) != 1 or n < 1:
        raise ValueError("nonuniform residues or length")
    times = np.arange(n + 1, dtype=np.int64) * p
    limits = np.unique(np.r_[(-times) % period, period])
    d = np.diff((limits[:-1, None] + times[None, :]) // period, axis=1)
    return d.astype(np.uint8), np.diff(limits), limits


def explicit(m, x, t):
    j, i = divmod(t % (17 * m + 9), 17)
    third = (j * x % m) + x >= m
    y = FULL[third.astype(int), i]
    mask = j == m
    y[mask] = TAIL[i[mask]]
    return y


def three(n, m=126322567, x=20442694):
    if n < 1 or n > 17 * m:
        raise ValueError("segment")
    batches = []
    counts = []
    for pos in range(17):
        span = (n + pos + 16) // 17
        series, freq, limits = intervals(span, x, m)
        # Replace the last span-1 starting blocks that would extend into the tail.
        j = np.arange(m - span + 1, m, dtype=np.int64)
        cut = np.searchsorted(limits, j * x % m, side="right") - 1
        np.add.at(freq, cut, -1)
        if np.any(freq < 0) or freq.sum() != m - len(j):
            raise ArithmeticError("count")
        keep = freq > 0
        batches.append(
            FULL[series[keep]].reshape(keep.sum(), 17 * span)[:, pos : pos + n]
        )
        counts.append(freq[keep])
    special = 17 * m - n + 1
    positions = np.arange(special, 17 * m + 9, dtype=np.int64)
    batches.append(explicit(m, x, positions[:, None] + np.arange(n)))
    counts.append(np.ones(len(positions), dtype=np.int64))
    return np.concatenate(batches), np.concatenate(counts)


def segment(n, counts):
    period = sum(counts)
    if counts[1] and counts[2]:
        d, f = three(n)
    else:
        tier = 2 if counts[2] else 1
        a, b, _ = intervals(n, counts[tier], period)
        d, f = a * tier, b
    if f.sum() != period or np.any(f <= 0):
        raise ArithmeticError("incorrect period")
    for i, size in enumerate(counts):
        if not np.all(f @ (d == i) == size):
            raise ArithmeticError("marginal")
    return d, f


def check():
    from collections import Counter

    tests = 0
    for m, x in [(2, 1), (5, 3), (13, 4), (233, 38)]:
        steps = np.concatenate(
            [FULL[((i + 1) * x) // m - (i * x) // m] for i in range(m)] + [TAIL]
        )
        for n in [1, 2, 8, 9, 10, 16, 17, 18, 23, 34, min(17 * m, 117)]:
            target = Counter(
                bytes(k)
                for k in np.lib.stride_tricks.sliding_window_view(np.tile(steps, 2), n)[
                    : len(steps)
                ]
            )
            d, f = three(n, m, x)
            got = Counter()
            for row, w in zip(d, f, strict=True):
                got[bytes(row)] += int(w)
            if got != target:
                raise ArithmeticError((m, n))
            tests += 1
    return tests


if __name__ == "__main__":
    print(check())
