"""Linear maximization over actual integer reservation tables by four parity bits."""

from itertools import product

import numpy as np

COST = (0, 1, 2, 2, 2, 1, 2, 2, 2)
GROUPS = tuple(tuple(i for i, c in enumerate(COST) if c == k) for k in range(3))
BITS = tuple(product((0, 1), repeat=4))


def rates(score):
    if len(score) != 9:
        raise ValueError("wrong menu")
    best = [max(index, key=lambda i: score[i]) for index in GROUPS]
    s, a, b = [score[i] for i in best]
    return best, a - s, b - s


def terms(n, one, two, odd):
    if n < odd:
        return ()
    pairs = n - odd
    if two >= 2 * one:
        return ((two, pairs),)
    # Number of available even increments below, across and above the kink n.
    early, mid = divmod(pairs, 2)
    return ((2 * one, early), (two, mid), (2 * (two - one), early))


def linear(people, capacity, scores):
    """Supports integers and Fractions as well as finite floating point prices."""
    if (
        len(people) != 4
        or len(scores) != 4
        or type(capacity) is not int
        or capacity < 0
    ):
        raise ValueError("inputs")
    n = list(map(int, people))
    if min(n) < 0 or not all(q == v for q, v in zip(n, people, strict=True)):
        raise ValueError("count")
    prices = [rates(row) for row in scores]
    menu = []
    for i, (_, a, d) in enumerate(prices):
        for r in (0, 1):
            for value, size in terms(n[i], a, d, r):
                if size and value > 0:
                    menu.append((value, i, r, size))
    menu.sort(key=lambda row: row[0], reverse=True)
    best = None
    for mask in BITS:
        if sum(mask) > capacity or any(mask[i] > n[i] for i in range(4)):
            continue
        room = (capacity - sum(mask)) // 2
        score = sum(r * prices[i][1] for i, r in enumerate(mask))
        use = list(mask)
        for price, i, bit, count in menu:
            if not room:
                break
            if mask[i] != bit:
                continue
            take = min(room, count)
            use[i] += 2 * take
            room -= take
            score += price * take
        if best is None or score > best[0]:
            best = score, use
    out = np.zeros((4, 9), dtype=np.int64)
    for i, (k, (cols, a, d)) in enumerate(zip(best[1], prices, strict=True)):
        pair = k // 2 if d >= 2 * a else max(0, k - n[i])
        single = k - 2 * pair
        out[i, cols] = [n[i] - pair - single, single, pair]
    if (
        np.min(out) < 0
        or not np.array_equal(out.sum(1), n)
        or (out @ COST).sum() > capacity
    ):
        raise ArithmeticError("infeasible schedule")
    return out
