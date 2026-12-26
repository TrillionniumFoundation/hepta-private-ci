"""Exact rational mixture specification; no model or evaluation data."""

from fractions import Fraction

Q = 1 << 24
SHIFTS = tuple(range(2, 10))
COMPONENTS = 8
MAX_K = 2048
MAX_N = 4096


def floor(value):
    return value.numerator // value.denominator


def observation(value):
    value = Fraction(value)
    if not -1 <= value <= 1:
        raise ValueError("observation outside fixed range")
    return floor(value * Q) + Q


def requirement(value):
    value = Fraction(value)
    if not -1 <= value <= 1:
        raise ValueError("requirement outside fixed range")
    return -floor(-value * Q) + Q


def update(words):
    if len(words) != 16 or any(type(x) is not int or not 0 <= x < 1 << 64 for x in words):
        raise ValueError("sixteen u64 input words required")
    version, n, k, threshold, value, r0, r1, r2, *wealth = words
    if version != 1 or not 0 <= n < MAX_N or not 2 <= k <= MAX_K:
        raise ValueError("schema, count or threshold")
    if not 0 <= threshold <= 2 * Q or not 0 <= value <= 2 * Q or r0 != 0 or r1 != 0 or r2 != 0:
        raise ValueError("bounded signal, requirement or reserved word")
    cap = COMPONENTS * k * Q
    if any(w > COMPONENTS * MAX_K * Q for w in wealth) or sum(wealth) >= cap:
        raise ValueError("wealth bound or previously stopped mixture")
    if n == 0 and any(w != Q for w in wealth):
        raise ValueError("original initial state required")
    after = []
    for shift, w in zip(SHIFTS, wealth, strict=True):
        factor = 1 + Fraction(value - threshold, (1 << shift) * Q)
        after.append(floor(Fraction(w * floor(factor * Q), Q)))
    total = sum(after)
    return [1, n + 1, total, int(total >= cap), *after]


def old_single_update(words):
    """Independent form of published V1 for recorded paired paths."""
    if len(words) != 8 or any(type(x) is not int or not 0 <= x < 1 << 64 for x in words):
        raise ValueError("eight u64 words")
    version, n, wealth, k, threshold, value, r0, r1 = words
    if version != 1 or not 0 <= n < MAX_N or not 2 <= k <= 4096:
        raise ValueError("single schema, count or threshold")
    if not 0 <= wealth < k * Q or n == 0 and wealth != Q:
        raise ValueError("single state")
    if not 0 <= threshold <= 2 * Q or not 0 <= value <= 2 * Q or r0 or r1:
        raise ValueError("single signal or reserved")
    factor = floor(Q * (1 + Fraction(value - threshold, 4 * Q)))
    after = floor(Fraction(wealth * factor, Q))
    return [1, n + 1, min(after, k * Q), int(after >= k * Q)]
