"""Independent fixed finite arithmetic oracles used only by qualification."""
from fractions import Fraction as F
from itertools import product
from interval_core import Interval


def exp_oracle(x):
    if abs(x) > 16:
        raise ValueError('Independent direct series is restricted to[-16,16]')
    t, term, total = abs(x), F(1), F(1)
    for j in range(1, 129):
        term *= t/j
        total += term
    omitted = term*t/129
    remainder = omitted/(1-t/130)
    positive = Interval(total, total+remainder)
    return Interval(1/positive.hi, 1/positive.lo) if x < 0 else positive


def log1p_oracle(x):
    if abs(x) > F(1, 3):
        raise ValueError('Independent alternating series domain exceeded')
    power, total = x, F(0)
    for j in range(1, 193):
        total += (1 if j % 2 else -1)*power/j
        power *= x
    error = abs(power)/(193*(1-abs(x)))
    return Interval(total-error, total+error)


def log_small_oracle(x):
    u = (x-1)/(x+1)
    plus, minus = log1p_oracle(u), log1p_oracle(-u)
    return Interval(plus.lo-minus.hi, plus.hi-minus.lo)


def log_oracle(m, power):
    a, b = log_small_oracle(m), log_small_oracle(F(2))
    endpoints = (power*b.lo, power*b.hi)
    return Interval(a.lo+min(endpoints), a.hi+max(endpoints))


def simplex_vertices(coefficients, lower, upper):
    n, vertices = len(coefficients), set()
    for free in range(n):
        fixed = tuple(j for j in range(n) if j != free)
        for choices in product((0, 1), repeat=n-1):
            candidate = [F(0)]*n
            for j, side in zip(fixed, choices):
                candidate[j] = (lower, upper)[side][j]
            candidate[free] = 1-sum(candidate)
            if lower[free] <= candidate[free] <= upper[free]:
                vertices.add(tuple(candidate))
    if not vertices:
        raise ValueError('Independent endpoint oracle found no feasible vertex')
    ordered = tuple(sorted(vertices))
    values = tuple(sum((c*p for c, p in zip(coefficients, row)), F(0)) for row in ordered)
    return {'vertices': ordered, 'values': values, 'maximum': max(values)}
