"""Independent exact-rational RNE oracle; authored, not an HIA evaluator.

No Hepta imports, machine-code loader, randomness or candidate execution.
Every arithmetic result is rounded from an exact Fraction, independently of
the Core software significand routines and the native SSE2 implementation.
"""
from fractions import Fraction
from functools import lru_cache

SIGN = 1 << 63
ONE = 0x3FF0000000000000
HALF = 0x3FE0000000000000
MIN_NORMAL = 0x0010000000000000
INFINITY = 0x7FF0000000000000
FRACTION_MASK = (1 << 52) - 1
COUNTS = {"add": 0, "multiply": 0, "divide": 0, "round": 0}
MAX_ARITHMETIC_OPERATIONS = 2_000_000


def need(condition, message):
    if not condition:
        raise ValueError(message)


def tick(kind):
    COUNTS[kind] += 1
    need(sum(COUNTS[k] for k in ("add", "multiply", "divide")) <=
         MAX_ARITHMETIC_OPERATIONS, "independent oracle operation budget")


@lru_cache(maxsize=32768)
def exact_value(bits):
    need(type(bits) is int and 0 <= bits < 1 << 64, "binary64 bit domain")
    exponent = (bits >> 52) & 2047
    fraction = bits & FRACTION_MASK
    need(exponent != 2047, "nonfinite bit pattern")
    significand = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    value = (Fraction(significand << power) if power >= 0 else
             Fraction(significand, 1 << -power))
    return -value if bits & SIGN else value


def _nearest_even(numerator, denominator):
    quotient, remainder = divmod(numerator, denominator)
    twice = 2 * remainder
    return quotient + int(twice > denominator or
                          (twice == denominator and quotient & 1))


def _scaled_nearest(numerator, denominator, power):
    if power >= 0:
        numerator <<= power
    else:
        denominator <<= -power
    return _nearest_even(numerator, denominator)


def round_binary64(value):
    """Round an exact finite rational to binary64, with gradual underflow.

    This oracle supports subnormal results so the restricted Core division
    contract can distinguish a normal rounding edge from a rejected result.
    Zero is positive here; the qualified positive-mass graph never needs a
    negative-zero result. It is not a complete IEEE special-value oracle.
    """
    COUNTS["round"] += 1
    need(type(value) is Fraction, "exact Fraction required")
    sign = SIGN if value < 0 else 0
    value = abs(value)
    if not value:
        return 0
    numerator, denominator = value.numerator, value.denominator
    exponent = numerator.bit_length() - denominator.bit_length()
    if exponent >= 0:
        if numerator < denominator << exponent:
            exponent -= 1
    elif numerator << -exponent < denominator:
        exponent -= 1
    if exponent < -1022:
        mantissa = _scaled_nearest(numerator, denominator, 1074)
        need(0 <= mantissa <= 1 << 52, "subnormal rounding range")
        return sign | mantissa
    if exponent > 1023:
        return sign | INFINITY
    mantissa = _scaled_nearest(numerator, denominator, 52 - exponent)
    need(1 << 52 <= mantissa <= 1 << 53, "normal rounding range")
    if mantissa == 1 << 53:
        mantissa >>= 1
        exponent += 1
    if exponent > 1023:
        return sign | INFINITY
    return sign | ((exponent + 1023) << 52) | (mantissa - (1 << 52))


def add(left, right):
    tick("add")
    return round_binary64(exact_value(left) + exact_value(right))


def multiply(left, right):
    tick("multiply")
    return round_binary64(exact_value(left) * exact_value(right))


def positive_normal(bits):
    return type(bits) is int and MIN_NORMAL <= bits < INFINITY


def divide_normal(left, right):
    """The declared gp_div_normal contract, derived via exact division.

    Inputs must be positive normal binary64 values. A rounded positive normal
    quotient is returned; invalid inputs, subnormal/zero rounded quotients and
    overflow return the zero sentinel. This does not implement the Core loop.
    """
    tick("divide")
    if not positive_normal(left) or not positive_normal(right):
        return 0
    result = round_binary64(exact_value(left) / exact_value(right))
    return result if positive_normal(result) else 0


def pairwise(values):
    """Fixed adjacent pairs; an odd last element is carried unchanged."""
    level = list(values)
    need(0 < len(level) <= 2178, "fixed reduction extent")
    while len(level) > 1:
        level = [add(level[i], level[i + 1])
                 for i in range(0, len(level) - 1, 2)] + (
                     [level[-1]] if len(level) & 1 else [])
    return level[0]


def seed_arrays(model):
    wp, wh = model[4], model[5]
    products = [multiply(wp[ip], wh[ih])
                for ip in range(33) for ih in range(33)]
    prior_sum = pairwise(products)
    values = [multiply(divide_normal(value, prior_sum), HALF)
              for value in products]
    masses = values + values
    need(all((959 << 52) <= x <= ONE for x in masses), "seed mass domain")
    need(ONE - 8192 <= pairwise(masses) <= ONE + 4096,
         "seed normalization domain")
    return masses, prior_sum


def advance_arrays(model, masses, cursor, observation):
    """A semantic numeric reference, never an owner or history certificate."""
    need(type(cursor) is int and 0 <= cursor < 64 and
         type(observation) is int and observation in (0, 1), "step domain")
    need(len(masses) == 2178, "two complete joint planes required")
    low = (959 - 14 * cursor) << 52
    need(all(low <= x <= ONE for x in masses), "input mass range")
    need(ONE - 8192 <= pairwise(masses) <= ONE + 4096,
         "input mass sum")
    p, pn, h, hn, _wp, _wh = model
    minus, plus, forecasts = [], [], []
    for ip in range(33):
        for ih in range(33):
            index = 33 * ip + ih
            old_minus, old_plus = masses[index], masses[1089 + index]
            if cursor == 0:
                next_minus, next_plus = old_minus, old_plus
            else:
                next_minus = add(multiply(old_minus, hn[ih]),
                                 multiply(old_plus, h[ih]))
                next_plus = add(multiply(old_plus, hn[ih]),
                                multiply(old_minus, h[ih]))
            em, ep = (pn[ip], p[ip]) if observation else (p[ip], pn[ip])
            minus.append(multiply(next_minus, em))
            plus.append(multiply(next_plus, ep))
            forecasts.append(add(multiply(next_plus, p[ip]),
                                 multiply(next_minus, pn[ip])))
    unnormalized = minus + plus
    evidence, forecast = pairwise(unnormalized), pairwise(forecasts)
    need(MIN_NORMAL <= evidence <= ONE + 16384 and
         MIN_NORMAL <= forecast <= ONE + 16384, "evidence/forecast range")
    result = [divide_normal(value, evidence) for value in unnormalized]
    next_low = (959 - 14 * (cursor + 1)) << 52
    need(all(next_low <= x <= ONE for x in result), "output mass range")
    need(ONE - 8192 <= pairwise(result) <= ONE + 4096,
         "output mass sum")
    return result, evidence, forecast


def count_snapshot():
    return dict(COUNTS)
