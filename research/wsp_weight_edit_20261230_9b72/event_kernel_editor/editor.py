"""Exact finite-event moment updates for a fixed policy and state law.

Mathematical reference; no neural checkpoint is loaded or edited. Each edge is
(next_state_or_None, probability, discount, immediate_return).
"""
from fractions import Fraction as F
from math import isqrt


def matvec(a, x):
    return [sum((v * w for v, w in zip(row, x)), F(0)) for row in a]


def inverse(a):
    n = len(a)
    if not 1 <= n <= 16 or any(len(row) != n for row in a):
        raise ValueError("bounded square matrix")
    b = [[F(x) for x in row] + [F(i == j) for j in range(n)] for i, row in enumerate(a)]
    for k in range(n):
        pivot = next((i for i in range(k, n) if b[i][k]), None)
        if pivot is None:
            raise ValueError("singular matrix")
        b[k], b[pivot] = b[pivot], b[k]
        scale = b[k][k]
        b[k] = [v / scale for v in b[k]]
        for i in range(n):
            if i != k:
                scale = b[i][k]
                b[i] = [v - scale * w for v, w in zip(b[i], b[k])]
    return [row[n:] for row in b]


def coefficients(edges):
    n = len(edges)
    if not 1 <= n <= 16:
        raise ValueError("bounded nonempty state space")
    k1, k2, cross = ([[F(0) for _ in range(n)] for _ in range(n)] for _ in range(3))
    r1, r2 = [F(0)] * n, [F(0)] * n
    for i, row in enumerate(edges):
        if not row or sum((F(e[1]) for e in row), F(0)) != 1:
            raise ValueError("each edge probability law must sum to one")
        for j, probability, discount, reward in row:
            p, d, c = F(probability), F(discount), F(reward)
            if p < 0 or not 0 <= d <= 1:
                raise ValueError("nonnegative probabilities and discount in [0,1]")
            r1[i] += p * c
            r2[i] += p * c * c
            if j is None:
                if d != 0:
                    raise ValueError("terminal edge must have zero continuation discount")
                continue
            if type(j) is not int or not 0 <= j < n:
                raise ValueError("known transient next state")
            k1[i][j] += p * d
            k2[i][j] += p * d * d
            cross[i][j] += p * c * d
    if max(map(sum, k1)) >= 1 or max(map(sum, k2)) >= 1:
        raise ValueError("strict row-substochastic moment kernels required")
    return {"K1": k1, "K2": k2, "C": cross, "r1": r1, "r2": r2}


def fundamental(k):
    return inverse([[F(i == j) - value for j, value in enumerate(row)] for i, row in enumerate(k)])


def moments(coef, g1=None, g2=None):
    g1 = fundamental(coef["K1"]) if g1 is None else g1
    g2 = fundamental(coef["K2"]) if g2 is None else g2
    mean = matvec(g1, coef["r1"])
    mixed = matvec(coef["C"], mean)
    second = matvec(g2, [a + 2 * b for a, b in zip(coef["r2"], mixed)])
    if any(s < m * m for m, s in zip(mean, second)):
        raise ArithmeticError("invalid second moment")
    return {"mean": mean, "second": second, "G1": g1, "G2": g2}


def update_inverse_row(g, old_row, new_row, index):
    """Sherman-Morrison update for I-K when one K row changes."""
    delta = [b - a for a, b in zip(old_row, new_row)]
    u = [row[index] for row in g]
    v = [sum((delta[i] * g[i][j] for i in range(len(g))), F(0)) for j in range(len(g))]
    denominator = 1 - sum((a * b for a, b in zip(delta, u)), F(0))
    if denominator <= 0:
        raise ArithmeticError("invalid rank-one denominator")
    return [[value + u[i] * v[j] / denominator for j, value in enumerate(row)]
            for i, row in enumerate(g)], denominator


def edit_one_event_row(edges, index, replacement):
    if type(index) is not int or not 0 <= index < len(edges):
        raise ValueError("known edited row")
    original = coefficients(edges)
    before = moments(original)
    changed = [list(row) for row in edges]
    changed[index] = list(replacement)
    candidate = coefficients(changed)
    g1, d1 = update_inverse_row(before["G1"], original["K1"][index], candidate["K1"][index], index)
    g2, d2 = update_inverse_row(before["G2"], original["K2"][index], candidate["K2"][index], index)
    after = moments(candidate, g1, g2)
    return before, after, candidate, (d1, d2)


def ndu_interval(value, initial_law, beta=F(1, 10), epsilon=F(1), bits=128):
    p = list(map(F, initial_law))
    if len(p) != len(value["mean"]) or any(x < 0 for x in p) or sum(p) != 1:
        raise ValueError("normalized initial law")
    beta, epsilon = F(beta), F(epsilon)
    if beta < 0 or epsilon <= 0 or not 16 <= bits <= 256:
        raise ValueError("bounded exact NDU parameters")
    mean = sum((a * b for a, b in zip(p, value["mean"])), F(0))
    second = sum((a * b for a, b in zip(p, value["second"])), F(0))
    variance = second - mean * mean
    if variance < 0:
        raise ArithmeticError("negative mixture variance")
    def roots(x):
        scale = 1 << bits
        scaled = x.numerator * scale * scale
        lo = isqrt(scaled // x.denominator)
        hi = lo if lo * lo * x.denominator == scaled else lo + 1
        return F(lo, scale), F(hi, scale)
    a, b = roots(epsilon + variance)
    c, d = roots(epsilon)
    return {"mean": mean, "variance": variance,
            "interval": (mean - beta * (b - c), mean - beta * (a - d))}
