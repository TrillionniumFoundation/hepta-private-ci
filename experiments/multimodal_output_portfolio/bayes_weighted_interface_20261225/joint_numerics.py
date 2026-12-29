"""Small guarded arithmetic for a fixed finite real-model derivative profile."""
from fractions import Fraction
import math

ETA = 4.0
MIN_MASS = Fraction(1, 2**900)


def real(value, name):
    if type(value) not in (int, float, Fraction):
        raise ValueError(name+' must be a finite real scalar, not a boolean')
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(name+' is not representable') from exc
    if not math.isfinite(result):
        raise ValueError(name+' must be finite')
    return result


def rational(value, name):
    real(value, name)
    return Fraction(value)


def total(values):
    try:
        result = math.fsum(values)
    except (OverflowError, ValueError) as exc:
        raise FloatingPointError('Unrepresentable finite sum') from exc
    if not math.isfinite(result):
        raise FloatingPointError('Nonfinite sum')
    return result


def product(*values):
    values = tuple(real(v, 'factor') for v in values)
    if any(v == 0 for v in values):
        return 0.0
    result = 1.0
    for value in values:
        result *= value
        if result == 0 or not math.isfinite(result):
            raise FloatingPointError('A nonzero product is not representable')
    return result


def divide(value, denominator):
    value, denominator = real(value, 'numerator'), real(denominator, 'denominator')
    if denominator <= 0:
        raise ValueError('A positive denominator is required')
    result = value/denominator
    if not math.isfinite(result) or (value != 0 and result == 0):
        raise FloatingPointError('A quotient is not representable')
    return result


def word(value):
    result = float(value)
    if not math.isfinite(result) or (value != 0 and result == 0):
        raise FloatingPointError('A positive exact mass is not representable')
    return result


def normalized_exp(logits):
    """Exact rational normalization of positive represented exponential words."""
    peak = max(logits)
    weights = tuple(math.exp(v-peak) for v in logits)
    if any(w == 0 or not math.isfinite(w) for w in weights):
        raise FloatingPointError('Positive exponential weight was lost')
    exact = tuple(Fraction(w) for w in weights)
    scale = sum(exact)
    return tuple(w/scale for w in exact)


def exp_difference(left_reward, right_reward):
    """exp(-eta*left)-exp(-eta*right), retaining a small payoff difference."""
    return product(math.exp(-ETA*right_reward),
                   math.expm1(-ETA*(left_reward-right_reward)))
