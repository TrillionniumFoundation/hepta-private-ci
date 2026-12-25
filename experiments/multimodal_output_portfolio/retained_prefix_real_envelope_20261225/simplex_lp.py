"""Exact bounded-simplex maximization with a complete primal witness."""
from fractions import Fraction as F
from interval_core import fraction


def maximize(coefficients, lower, upper):
    if not (type(coefficients) is tuple and type(lower) is tuple and type(upper) is tuple
            and 1 <= len(coefficients) <= 10 and len(lower) == len(upper) == len(coefficients)):
        raise ValueError('A complete bounded-simplex layout is required')
    c, lo, hi = (tuple(fraction(x) for x in row) for row in (coefficients, lower, upper))
    if any(not 0 <= a <= b <= 1 for a, b in zip(lo, hi)):
        raise ValueError('Invalid probability coordinate interval')
    if sum(lo) > 1 or sum(hi) < 1:
        raise ValueError('Probability intervals do not intersect the simplex')
    order = tuple(sorted(range(len(c)), key=lambda j: (-c[j], j)))
    answer, remaining = list(lo), F(1)-sum(lo)
    for j in order:
        used = min(remaining, hi[j]-lo[j])
        answer[j] += used
        remaining -= used
    if remaining != 0 or sum(answer) != 1:
        raise ArithmeticError('Exact simplex fill did not conserve mass')
    value = fraction(sum((c[j]*answer[j] for j in range(len(c))), F(0)))
    return {'maximum': value, 'probabilities': tuple(answer), 'order': order,
            'coefficients': c, 'lower': lo, 'upper': hi}
