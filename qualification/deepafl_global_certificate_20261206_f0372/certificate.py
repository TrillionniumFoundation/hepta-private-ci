"""Exact half-gradient bounds without forming the original-coordinate Hessian."""
from decimal import Decimal, ROUND_CEILING, localcontext
from fractions import Fraction
from math import isqrt

import numpy as np


def shape(value):
    if not isinstance(value, list) or not value or not isinstance(value[0], list) or not value[0]:
        raise ValueError('nonempty exact matrix required')
    columns = len(value[0])
    if any(not isinstance(row, list) or len(row) != columns for row in value):
        raise ValueError('ragged exact matrix')
    return len(value), columns


def transpose(value):
    shape(value)
    return list(map(list, zip(*value)))


def multiply(left, right):
    if shape(left)[1] != shape(right)[0]:
        raise ValueError('exact matrix product shape')
    columns = transpose(right)
    return [[sum((x*y for x, y in zip(row, column)), Fraction(0))
             for column in columns] for row in left]


def add(left, right, coefficient=Fraction(1)):
    if shape(left) != shape(right):
        raise ValueError('exact matrix sum shape')
    return [[x+coefficient*y for x, y in zip(row, other)] for row, other in zip(left, right)]


def squared_norm(value):
    shape(value)
    return sum((x*x for row in value for x in row), Fraction(0))


def dyadic(value):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float64 or value.ndim != 2
            or min(value.shape) == 0 or max(value.shape) > 64 or not np.isfinite(value).all()):
        raise ValueError('bounded finite binary64 matrix required')
    return [[Fraction.from_float(float(x)) for x in row] for row in value]


def scaled_integer(value, denominator):
    shape(value)
    if type(denominator) is not int or denominator <= 0:
        raise ValueError('positive exact denominator required')
    if any(type(x) is not int for row in value for x in row):
        raise ValueError('exact integer entries required')
    return [[Fraction(x, denominator) for x in row] for row in value]


def record(value):
    value = Fraction(value)
    with localcontext() as context:
        context.prec = 24
        context.rounding = ROUND_CEILING
        display = str(Decimal(value.numerator)/Decimal(value.denominator))
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator),
            'upper_decimal_display': display}


def record_matrix(value):
    return [[{'numerator': str(x.numerator), 'denominator': str(x.denominator)}
             for x in row] for row in value]


def upper_sqrt(value):
    if value < 0:
        raise ValueError('negative squared bound')
    if value == 0:
        return Fraction(0)
    places = max(0, 20-(len(str(value.numerator))-len(str(value.denominator)))//2)
    scale = 10**places
    numerator = value.numerator*scale*scale
    root = isqrt(numerator//value.denominator)
    if root*root*value.denominator < numerator:
        root += 1
    result = Fraction(root, scale)
    if result*result < value:
        raise ArithmeticError('invalid outward square root')
    return result


def accuracy(g, omega, gamma, residual_norm2):
    if not isinstance(gamma, Fraction) or gamma <= 0 or residual_norm2 < 0:
        raise ValueError('positive exact gamma and nonnegative trusted residual norm required')
    if shape(g) != shape(omega):
        raise ValueError('candidate and half-gradient shape')
    g2, omega2 = squared_norm(g), squared_norm(omega)
    parameter2, gap = g2/gamma**2, g2/gamma
    relative2 = parameter2/max(Fraction(1), omega2)
    parameter_pass = relative2 <= Fraction(1, 10**16)
    gap_pass = gap <= (1+residual_norm2)/10**8
    return {'half_gradient_squared_norm': record(g2), 'candidate_squared_norm': record(omega2),
        'residual_squared_norm': record(residual_norm2), 'gamma': record(gamma),
        'parameter_squared_upper': record(parameter2), 'parameter_upper': record(upper_sqrt(parameter2)),
        'relative_parameter_squared_upper': record(relative2),
        'relative_parameter_upper': record(upper_sqrt(relative2)), 'objective_gap_upper': record(gap),
        'parameter_gate_pass': parameter_pass, 'objective_gate_pass': gap_pass,
        'accepted_frozen_accuracy_gate': parameter_pass and gap_pass}


def calculate(a_z, g_z, residuals_z, w_float, omega_float, denominator, gamma):
    if not isinstance(gamma, Fraction) or gamma <= 0:
        raise ValueError('positive exact gamma required before certificate work')
    w, omega = dyadic(w_float), dyadic(omega_float)
    a, cross = scaled_integer(a_z, denominator**2), scaled_integer(g_z, denominator**2)
    r, d = shape(omega)
    if shape(w)[0] != d or shape(a) != (r, r) or shape(cross) != (r, shape(w)[1]):
        raise ValueError('fixed residual objective dimensions')
    if not 1 <= len(residuals_z) <= 4 or sum(shape(value)[0] for value in residuals_z) > 1077:
        raise ValueError('bounded original residual rows required')
    residual_norm2 = Fraction(0)
    for value in residuals_z:
        if shape(value)[1] != shape(w)[1]:
            raise ValueError('residual class dimension')
        residual_norm2 += squared_norm(scaled_integer(value, denominator))
    projected = multiply(omega, w)
    g = add(multiply(add(multiply(a, projected), cross, Fraction(-1)), transpose(w)), omega, gamma)
    return {'report': accuracy(g, omega, gamma, residual_norm2), 'g': g, 'w': w, 'omega': omega}


def raw_gradient(features_z, residuals_z, w, omega, denominator, gamma):
    if len(features_z) != len(residuals_z) or not features_z:
        raise ValueError('matching raw clients required')
    projected = multiply(omega, w)
    total = None
    for f_z, r_z in zip(features_z, residuals_z):
        f, residual = scaled_integer(f_z, denominator), scaled_integer(r_z, denominator)
        error = add(multiply(f, projected), residual, Fraction(-1))
        contribution = multiply(transpose(f), error)
        total = contribution if total is None else add(total, contribution)
    return add(multiply(total, transpose(w)), omega, gamma)


def controls():
    zero, one = [[Fraction(0)]], [[Fraction(1)]]
    omega, gamma = [[Fraction(3)]], Fraction(100)
    g = raw_gradient([[[0]]], [[[0]]], one, omega, 1, gamma)
    bound = accuracy(g, omega, gamma, Fraction(0))
    exact = raw_gradient([[[1]]], [[[1]]], one, [[Fraction(1, 2)]], 1, Fraction(1))
    checks = [
        {'name': 'strong_convexity_equality_case', 'half_gradient': record_matrix(g),
         'bound': bound, 'pass': g == [[Fraction(300)]]
          and bound['parameter_squared_upper']['numerator'] == '9'
          and bound['parameter_squared_upper']['denominator'] == '1'
          and bound['objective_gap_upper']['numerator'] == '900'
          and bound['objective_gap_upper']['denominator'] == '1'
          and not bound['accepted_frozen_accuracy_gate']},
        {'name': 'closed_form_exact_optimum', 'half_gradient': record_matrix(exact),
         'pass': exact == zero and accuracy(exact, [[Fraction(1, 2)]], Fraction(1), Fraction(1))['accepted_frozen_accuracy_gate']}
    ]
    for name, operation in [
        ('zero_gamma', lambda: accuracy(zero, one, Fraction(0), Fraction(0))),
        ('negative_gamma', lambda: accuracy(zero, one, Fraction(-1), Fraction(0))),
        ('matrix_dimension_mismatch', lambda: multiply(one, [[Fraction(1)], [Fraction(2)]])),
    ]:
        try:
            operation()
            checks.append({'name': name, 'pass': False})
        except ValueError as error:
            checks.append({'name': name, 'pass': True, 'refusal': str(error)})
    return {'checks': checks, 'all_pass': all(row['pass'] for row in checks)}
