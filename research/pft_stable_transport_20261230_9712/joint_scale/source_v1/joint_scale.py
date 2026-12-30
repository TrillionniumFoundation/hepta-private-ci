"""Unique exact scalar minimizer of a declared joint-edit cost upper envelope."""
from fractions import Fraction as F


def objective(u, a, b, c):
    u, a, b, c = map(F, [u, a, b, c])
    if not 0 < u <= 1 or min(a, b) < 0 or c <= 0:
        raise ValueError('positive domain and nonnegative envelope required')
    return (a+b*u)**2+c*(1/u-1)**2


def quartic(u, a, b, c):
    u, a, b, c = map(F, [u, a, b, c])
    return b*b*u**4+a*b*u**3+c*u-c


def minimize_envelope(a, b, c, steps=128):
    a, b, c = map(F, [a, b, c])
    if min(a, b) < 0 or c <= 0 or type(steps) is not int or steps < 1:
        raise ValueError('invalid fixed scalar-envelope problem')
    if b == 0:
        return {'u_lower': F(1), 'u_upper': F(1), 'chosen_u': F(1),
                'head_scale': F(1), 'upper_objective': a*a, 'optimum_gap_upper': F(0), 'steps': 0}
    low, high, completed = F(0), F(1), 0
    for _ in range(steps):
        completed += 1
        mid = (low+high)/2
        value = quartic(mid, a, b, c)
        if value < 0:
            low = mid
        elif value > 0:
            high = mid
        else:
            low = high = mid
            break
    if low <= 0:
        raise ArithmeticError('fixed precision did not isolate a positive root')
    if not quartic(low, a, b, c) <= 0 <= quartic(high, a, b, c):
        raise ArithmeticError('quartic sign bracket failed')
    curvature_upper = 2*b*b+6*c/(low**4)
    value = objective(high, a, b, c)
    gap = curvature_upper*(high-low)**2/2
    return {'u_lower': low, 'u_upper': high, 'chosen_u': high,
            'head_scale': 1/high, 'upper_objective': value,
            'optimum_gap_upper': gap, 'steps': completed,
            'scope': 'Global minimizer enclosure of the supplied upper envelope, not of actual edit energy.'}
