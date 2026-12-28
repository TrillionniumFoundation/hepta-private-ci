"""Offline sample planning for independent clusters with paired bounded losses."""

from fractions import Fraction
from math import isqrt


def _number(value):
    if type(value) not in (int, str, Fraction):
        raise ValueError("supply an integer, a rational string or a Fraction")
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("invalid rational") from exc


def _upper_neglog(p):
    # A partial exponential sum lower-bounds exp(x) at x >= 0.
    def large_enough(k):
        term = total = Fraction(1)
        for j in range(1, 41):
            term *= Fraction(k, 100 * j)
            total += term
        return p * total > 1

    low, high = 0, 100
    while not large_enough(high):
        high *= 2
    while high - low > 1:
        middle = (low + high) // 2
        if large_enough(middle):
            high = middle
        else:
            low = middle
    return Fraction(high, 100)


def _terms(weights, variance_caps, alpha, beta, mode):
    if mode == "paired":
        if variance_caps is None or len(variance_caps) != len(weights):
            raise ValueError("supply one paired cluster variance cap per stratum")
        if any(v <= 0 or v > 1 for v in variance_caps):
            raise ValueError("each variance cap must be in (0, 1]")
        q = tuple(w * w * v for w, v in zip(weights, variance_caps))
        return q, (1 - alpha) / alpha, (1 - beta) / beta
    if mode == "separate" and variance_caps is None:
        q = tuple(w * w for w in weights)
        return q, 2 * _upper_neglog(alpha / 2), 2 * _upper_neglog(beta)
    raise ValueError("use paired with variance caps or separate with None")


def _allocate(q, total):
    """Minimize sum(q[h] / n[h]) over positive counts with fixed total."""
    # Start near proportional-to-square-root allocation. Only this initial
    # guess is approximate. Scaling by the largest term keeps the sum nonzero.
    top = max(q)
    root = [isqrt(int(x * total**2 / top)) for x in q]
    denom = sum(root)
    n = [1 + (total - len(q)) * r // denom for r in root]
    indices = range(len(n))

    def gain(i):
        return q[i] / (n[i] * (n[i] + 1))

    def loss(i):
        return q[i] / (n[i] * (n[i] - 1))

    for _ in range(total - sum(n)):
        n[max(indices, key=gain)] += 1
    while max(n) > 1:
        add = max(indices, key=gain)
        take = min((i for i in indices if n[i] > 1), key=loss)
        if gain(add) <= loss(take):
            break
        n[add] += 1
        n[take] -= 1
    return n


def _scale(q, counts):
    return sum(x / n for x, n in zip(q, counts))


def _sufficient(gap, a, b, scale):
    # Equivalent to gap >= sqrt(a * scale) + sqrt(b * scale) for gap > 0.
    rest = gap**2 - (a + b) * scale
    return rest >= 0 and rest**2 >= 4 * a * b * scale**2


def _sequence(values):
    if not isinstance(values, (tuple, list)):
        raise ValueError("supply a list or tuple in frozen stratum order")
    return tuple(map(_number, values))


def minimum(weights, variance_caps, gap, *, alpha="1/20", beta="1/5", mode="paired", margin=0):
    """Return the least total certified by one single-look planning inequality.

    In each stratum, average baseline minus candidate loss inside each
    independent cluster, then give each cluster equal weight. Both arm
    losses must be in [0, 1]. The target mean is margin + gap. Supply
    exact inputs and freeze every assumption before inspecting outcomes.
    """
    w = _sequence(weights)
    if not w or min(w) <= 0 or sum(w) != 1:
        raise ValueError("positive stratum weights must sum to one")
    caps = None if variance_caps is None else _sequence(variance_caps)
    alpha, beta, gap, margin = map(_number, (alpha, beta, gap, margin))
    if alpha <= 0 or beta <= 0 or alpha + beta >= 1:
        raise ValueError("positive alpha and beta must sum to less than one")
    if margin < 0 or gap <= 0 or margin + gap > 1:
        raise ValueError("require margin >= 0, gap > 0 and margin + gap <= 1")
    q, a, b = _terms(w, caps, alpha, beta, mode)

    def enough(total):
        return _sufficient(gap, a, b, _scale(q, _allocate(q, total)))

    low, high = len(q) - 1, len(q)
    while not enough(high):
        low, high = high, 2 * high
    while high - low > 1:
        middle = (low + high) // 2
        if enough(middle):
            high = middle
        else:
            low = middle
    counts = _allocate(q, high)
    previous = _allocate(q, low) if low >= len(q) else None
    return {
        "mode": mode,
        "weights": list(map(str, w)),
        "variance_caps": None if caps is None else list(map(str, caps)),
        "margin": str(margin),
        "gap": str(gap),
        "alpha": str(alpha),
        "beta": str(beta),
        "a": str(a),
        "b": str(b),
        "min_total": high,
        "counts": counts,
        "scale": str(_scale(q, counts)),
        "previous_counts": previous,
        "previous_scale": str(_scale(q, previous)) if previous else None,
    }
