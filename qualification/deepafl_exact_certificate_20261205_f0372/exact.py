"""Bounded exact-rational audit of the declared real quadratic objective.

Finite binary64 inputs are interpreted as their exact dyadic rational values.
No floating-point arithmetic is used to establish the certificate inequalities.
"""
from decimal import Decimal, localcontext, ROUND_CEILING
from fractions import Fraction
from math import isqrt

import numpy as np


def rational_matrix(value):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float64 or value.ndim != 2
            or min(value.shape) == 0 or max(value.shape) > 64 or not np.isfinite(value).all()):
        raise ValueError('finite nonempty bounded binary64 matrix required')
    return [[Fraction.from_float(float(x)) for x in row] for row in value]


def transpose(a):
    return list(map(list, zip(*a)))


def multiply(a, b):
    if len(a[0]) != len(b):
        raise ValueError('matrix product shape')
    bt = transpose(b)
    return [[sum((x*y for x, y in zip(row, column)), Fraction(0))
             for column in bt] for row in a]


def subtract(a, b):
    return [[x-y for x, y in zip(row, other)] for row, other in zip(a, b)]


def flatten(a):
    return [x for column in transpose(a) for x in column]


def matrix_from_vector(vector, rows, columns):
    return [[vector[j*rows+i] for j in range(columns)] for i in range(rows)]


def squared_norm(a):
    return sum((x*x for row in a for x in row), Fraction(0))


def describe(q):
    with localcontext() as context:
        context.prec = 16
        context.rounding = ROUND_CEILING
        display = str(Decimal(q.numerator) / Decimal(q.denominator))
    return {'numerator': str(q.numerator), 'denominator': str(q.denominator),
            'upper_decimal_display': display}


def upper_sqrt(q):
    if q < 0:
        raise ValueError('negative squared bound')
    if q == 0:
        return Fraction(0)
    # A magnitude-aware exact integer ceiling; no floating logarithm or sqrt.
    places = max(0, 20-(len(str(q.numerator))-len(str(q.denominator)))//2)
    scale = 10**places
    numerator = q.numerator*scale*scale
    value = isqrt(numerator//q.denominator)
    if value*value*q.denominator < numerator:
        value += 1
    result = Fraction(value, scale)
    assert result*result >= q
    return result


def problem(f, w, residual, gamma):
    if not np.isfinite(gamma) or gamma <= 0:
        raise ValueError('positive finite binary64 gamma required')
    f, w, residual = map(rational_matrix, (f, w, residual))
    n, r, d, c = len(f), len(f[0]), len(w), len(w[0])
    if len(residual) != n or len(residual[0]) != c or r*d > 32:
        raise ValueError('incompatible or excessive exact-audit dimension')
    gamma = Fraction.from_float(float(gamma))
    a, c_matrix = multiply(transpose(f), f), multiply(w, transpose(w))
    cross = multiply(multiply(transpose(f), residual), transpose(w))
    normal = [[a[i % r][j % r]*c_matrix[i//r][j//r]
               + (gamma if i == j else 0) for j in range(r*d)] for i in range(r*d)]
    return {'f': f, 'w': w, 'residual': residual, 'gamma': gamma,
            'normal': normal, 'rhs': flatten(cross), 'r': r, 'd': d, 'n': n, 'c': c}


def bareiss_reference(p):
    """Exact original-coordinate solve, independent of residual-subspace code."""
    normal, rhs = p['normal'], p['rhs']
    denominator = max(x.denominator for row in normal for x in row)
    denominator = max(denominator, *(x.denominator for x in rhs))
    assert denominator & (denominator-1) == 0
    augmented = [[int(x*denominator) for x in row]+[int(rhs[i]*denominator)]
                 for i, row in enumerate(normal)]
    assert all(Fraction(augmented[i][j], denominator) == normal[i][j]
               for i in range(len(rhs)) for j in range(len(rhs)))
    assert all(Fraction(augmented[i][-1], denominator) == rhs[i] for i in range(len(rhs)))
    previous = 1
    for k in range(len(rhs)-1):
        pivot = augmented[k][k]
        if pivot <= 0:
            raise ValueError('expected positive SPD leading Bareiss pivot')
        for i in range(k+1, len(rhs)):
            for j in range(k+1, len(rhs)+1):
                numerator = augmented[i][j]*pivot-augmented[i][k]*augmented[k][j]
                quotient, remainder = divmod(numerator, previous)
                if remainder:
                    raise ArithmeticError('non-exact Bareiss division')
                augmented[i][j] = quotient
            augmented[i][k] = 0
        previous = pivot
    if augmented[-1][-2] <= 0:
        raise ValueError('nonpositive final SPD pivot')
    x = [Fraction(0) for _ in rhs]
    for i in reversed(range(len(rhs))):
        tail = sum((augmented[i][j]*x[j] for j in range(i+1, len(rhs))), Fraction(0))
        x[i] = (Fraction(augmented[i][-1])-tail)/augmented[i][i]
    omega = matrix_from_vector(x, p['r'], p['d'])
    assert all(value == 0 for row in gradient(p, omega) for value in row)
    return omega


def gradient(p, omega):
    error = subtract(multiply(multiply(p['f'], omega), p['w']), p['residual'])
    result = multiply(multiply(transpose(p['f']), error), transpose(p['w']))
    return [[x+p['gamma']*weight for x, weight in zip(row, weights)]
            for row, weights in zip(result, omega)]


def objective(p, omega):
    error = subtract(multiply(multiply(p['f'], omega), p['w']), p['residual'])
    return squared_norm(error)+p['gamma']*squared_norm(omega)


def certificate(p, omega, preconditioner=None):
    g = gradient(p, omega)
    g2, scale = squared_norm(g), max(Fraction(1), squared_norm(omega))
    parameter_bound2, gap_bound = g2/p['gamma']**2, g2/p['gamma']
    result = {'strong_convexity_parameter_squared': describe(parameter_bound2),
              'strong_convexity_parameter_upper': describe(upper_sqrt(parameter_bound2)),
              'strong_convexity_gap_upper': describe(gap_bound),
              'gradient_squared': describe(g2)}
    if preconditioner is not None:
        m = rational_matrix(preconditioner)
        if len(m) != len(p['rhs']) or len(m[0]) != len(p['rhs']):
            raise ValueError('preconditioner shape')
        product = multiply(m, p['normal'])
        defect = [[(1 if i == j else 0)-value for j, value in enumerate(row)]
                  for i, row in enumerate(product)]
        q = max(sum(map(abs, row), Fraction(0)) for row in defect)
        detail = {'defect_infinity_norm': describe(q), 'qualified': q < 1}
        if q < 1:
            mg = multiply(m, [[value] for value in flatten(g)])
            error_infinity = max(abs(row[0]) for row in mg)/(1-q)
            tightened2 = len(p['rhs'])*error_infinity**2
            tightened_gap = error_infinity*sum(map(abs, flatten(g)), Fraction(0))
            detail.update({'parameter_squared_upper': describe(tightened2),
                           'parameter_upper': describe(upper_sqrt(tightened2)),
                           'objective_gap_upper': describe(tightened_gap)})
            parameter_bound2, gap_bound = min(parameter_bound2, tightened2), min(gap_bound, tightened_gap)
        result['preconditioner'] = detail
    relative2 = parameter_bound2/scale
    objective_scale = 1+squared_norm(p['residual'])
    accepted = relative2 <= Fraction(1, 10**16) and gap_bound <= objective_scale/Fraction(10**8)
    result.update({'best_parameter_squared_upper': describe(parameter_bound2),
        'best_parameter_upper': describe(upper_sqrt(parameter_bound2)),
        'best_relative_parameter_upper': describe(upper_sqrt(relative2)),
        'best_objective_gap_upper': describe(gap_bound), 'accepted_frozen_accuracy_gate': accepted})
    return result, parameter_bound2, gap_bound
