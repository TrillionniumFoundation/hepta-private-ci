#!/usr/bin/env python3
"""Outward fixed-point enclosures for the optimal oscillation-only KL bound.

The theory covers every r >= 0. This numeric API deliberately admits only
r == 0 or 1/1024 <= r <= 16, as exact Fraction inputs of bounded size.
No floating point exponential or logarithm is used in any bound.
"""
from fractions import Fraction

BITS = 256
SCALE = 1 << BITS
EXP_TERMS = 64
LOG_TERMS = 128
ZERO = (0, 0)
ONE = (SCALE, SCALE)
MAX_INPUT_BITS = 256

def ceil_div(n, d):
    if type(n) is not int or type(d) is not int or d <= 0:
        raise ValueError("integer numerator and positive denominator required")
    return -((-n) // d)

def add(a, b):
    return (a[0] + b[0], a[1] + b[1])

def neg(a):
    return (-a[1], -a[0])

def sub(a, b):
    return add(a, neg(b))

def mul(a, b):
    p = [a[i] * b[j] for i in (0, 1) for j in (0, 1)]
    return (min(p) // SCALE, ceil_div(max(p), SCALE))

def div(a, b):
    if b[0] <= 0 or b[1] < b[0]:
        raise ValueError("strictly positive divisor interval required")
    lo = min((a[i] * SCALE) // b[j] for i in (0, 1) for j in (0, 1))
    hi = max(ceil_div(a[i] * SCALE, b[j]) for i in (0, 1) for j in (0, 1))
    return (lo, hi)

def div_int(a, n):
    if type(n) is not int or n <= 0:
        raise ValueError("positive integer divisor required")
    return (a[0] // n, ceil_div(a[1], n))

def times_int(a, n):
    if type(n) is not int:
        raise ValueError("integer multiplier required")
    return (a[0] * n, a[1] * n) if n >= 0 else (a[1] * n, a[0] * n)

def rational(x):
    if type(x) is not Fraction:
        raise TypeError("exact Fraction required")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_INPUT_BITS:
        raise ValueError("rational input bit bound exceeded")
    n = x.numerator * SCALE
    return (n // x.denominator, ceil_div(n, x.denominator))

def exp_nonnegative(x):
    if x[0] < 0 or x[1] < x[0] or x[1] > 16 * SCALE:
        raise ValueError("exp domain is a nonnegative interval bounded by 16")
    y, reductions = x, 0
    while y[1] > SCALE // 8:
        y = div_int(y, 2)
        reductions += 1
        if reductions > 7:
            raise ValueError("exp range reduction bound exceeded")
    term, total = ONE, ONE
    for n in range(1, EXP_TERMS + 1):
        term = div_int(mul(term, y), n)
        total = add(total, term)
    # Exact next Taylor term lies within next_term. Subsequent ratios
    # are at most y/(EXP_TERMS+2), hence the geometric upper remainder.
    next_term = div_int(mul(term, y), EXP_TERMS + 1)
    ratio = div_int(y, EXP_TERMS + 2)
    tail = div(next_term, sub(ONE, ratio))
    total = (total[0], total[1] + tail[1])
    for _ in range(reductions):
        total = mul(total, total)
    return total

def _log_unit(x):
    if x[0] < SCALE or x[1] > 2 * SCALE or x[1] < x[0]:
        raise ValueError("unit log domain must lie in [1,2]")
    t = div(sub(x, ONE), add(x, ONE))
    t2 = mul(t, t)
    power, total = t, ZERO
    for j in range(LOG_TERMS):
        total = add(total, div_int(power, 2 * j + 1))
        power = mul(power, t2)
    # power encloses t^(2*LOG_TERMS+1).
    tail = div(div_int(power, 2 * LOG_TERMS + 1), sub(ONE, t2))
    return (2 * total[0], 2 * (total[1] + tail[1]))

LOG_TWO = _log_unit((2 * SCALE, 2 * SCALE))

def _log_fixed_endpoint(q):
    if type(q) is not int or q <= 0:
        raise ValueError("positive fixed-point endpoint required")
    k = q.bit_length() - 1 - BITS
    if k >= 0:
        divisor = 1 << k
        u = (q // divisor, ceil_div(q, divisor))
    else:
        u = (q << (-k), q << (-k))
    return add(_log_unit(u), times_int(LOG_TWO, k))

def log_positive(x):
    if x[0] <= 0 or x[1] < x[0]:
        raise ValueError("positive interval required")
    return (_log_fixed_endpoint(x[0])[0], _log_fixed_endpoint(x[1])[1])

def optimal_kl_interval(r):
    if type(r) is not Fraction:
        raise TypeError("exact Fraction required")
    if r == 0:
        return {"C": ZERO, "q_star": None, "r": r}
    if r < Fraction(1, 1024) or r > 16:
        raise ValueError("numeric r domain is {0} union [1/1024,16]")
    rr = rational(r)
    a = sub(exp_nonnegative(rr), ONE)
    c = add(sub(log_positive(div(a, rr)), ONE), div(rr, a))
    q = sub(div(ONE, rr), div(ONE, a))
    return {"C": c, "q_star": q, "r": r}

def inverse_bracket(kappa, steps=72):
    if type(kappa) is not Fraction or not Fraction(1, 1000) <= kappa <= 4:
        raise ValueError("numeric inverse domain is [1/1000,4]")
    if type(steps) is not int or not 1 <= steps <= 72:
        raise ValueError("inverse step count must be in [1,72]")
    target = rational(kappa)
    lo, hi = Fraction(0), Fraction(16)
    high_value = optimal_kl_interval(hi)["C"]
    if high_value[0] <= target[1]:
        raise ArithmeticError("initial upper bracket did not separate")
    for _ in range(steps):
        mid = (lo + hi) / 2
        value = optimal_kl_interval(mid)["C"]
        if value[1] < target[0]:
            lo = mid
        elif value[0] > target[1]:
            hi = mid
        else:
            raise ArithmeticError("directed interval cannot separate bisection point")
    low_value = optimal_kl_interval(lo)["C"]
    high_value = optimal_kl_interval(hi)["C"]
    if not low_value[1] < target[0] or not high_value[0] > target[1]:
        raise ArithmeticError("final root bracket failed")
    return {"kappa": kappa, "lower": lo, "upper": hi,
            "C_lower_endpoint": low_value, "C_upper_endpoint": high_value,
            "steps": steps}

def decimal_endpoint(n, upper=False, places=30):
    if type(n) is not int or type(places) is not int or not 0 <= places <= 50:
        raise ValueError("bounded decimal rendering required")
    scale = 10 ** places
    v = ceil_div(n * scale, SCALE) if upper else (n * scale) // SCALE
    sign = "-" if v < 0 else ""
    v = abs(v)
    return sign + str(v // scale) + ("." + str(v % scale).zfill(places) if places else "")

def interval_record(x):
    return {"lower_scaled_integer": str(x[0]), "upper_scaled_integer": str(x[1]),
            "scale_bits": BITS, "lower_decimal": decimal_endpoint(x[0]),
            "upper_decimal": decimal_endpoint(x[1], upper=True),
            "width_scaled_integer": str(x[1] - x[0])}

def fraction_record(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}

