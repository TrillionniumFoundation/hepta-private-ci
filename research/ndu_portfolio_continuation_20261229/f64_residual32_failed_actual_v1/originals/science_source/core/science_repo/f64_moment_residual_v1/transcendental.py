"""Outward transcendental enclosures using positive rational series only."""
from math import isqrt
from .arithmetic import RAW_BITS
from .contract import Interval


def sqrt_grid96(value, a):
    w = a.work
    zero = a.rational(0)
    w.check(a.compare(value, zero) >= 0, "SQRT_DOMAIN")
    w.begin("integer_sqrt96")
    a._q(value)
    n, d = value.numerator, value.denominator
    if n.bit_length() + 192 > RAW_BITS:
        w.fail("RAW_BITS")
    scaled = n << 192
    q = isqrt(scaled // d)
    up = q + 1
    if 2 * up.bit_length() + d.bit_length() > RAW_BITS:
        w.fail("RAW_BITS")
    exact = q * q * d == scaled
    if q * q * d > scaled or up * up * d < scaled:
        w.fail("SQRT_POSTCONDITION")
    w.done()
    lower = a.rational(q, 1 << 96)
    upper = lower if exact else a.rational(up, 1 << 96)
    return Interval(lower, upper)


def _log_positive_interval(y, a):
    one, two = a.rational(1), a.rational(2)
    a.work.check(a.compare(y, one) >= 0, "LOG_DOMAIN")
    a.work.check(a.compare(y, a.rational(5, 2)) <= 0, "LOG_BIN_DOMAIN")
    t = a.divide(a.subtract(y, one), a.add(y, one))
    t2 = a.multiply(t, t)
    power, total = t, a.rational(0)
    for j in range(41):
        total = a.add(total, a.divide(power, a.rational(2 * j + 1)))
        if j != 40:
            power = a.multiply(power, t2)
    lower = a.multiply(two, total)
    omitted_power = a.multiply(power, t2)
    tail_den = a.multiply(a.rational(83), a.subtract(one, t2))
    tail = a.divide(a.multiply(two, omitted_power), tail_den)
    return Interval(lower, a.add(lower, tail))


def _binade(lower, a):
    w = a.work
    w.begin("binade")
    a._q(lower)
    n, d = lower.numerator, lower.denominator
    if n < d or n <= 0:
        w.fail("COSH_BIN_DOMAIN")
    k = n.bit_length() - d.bit_length()
    if not 0 <= k <= 7 or d.bit_length() + k + 1 > RAW_BITS:
        w.fail("COSH_BIN_DOMAIN")
    if n < d << k:
        k -= 1
    if not 0 <= k <= 6 or not (d << k <= n < d << (k + 1)):
        w.fail("COSH_BIN_POSTCONDITION")
    w.done()
    return k


def log_cosh_interval(value, a):
    w = a.work
    zero, one, two = a.rational(0), a.rational(1), a.rational(2)
    x = a.absolute(value)
    w.check(a.compare(x, a.rational(4)) <= 0, "LOGCOSH_DOMAIN")
    if a.compare(x, zero) == 0:
        return Interval(zero, zero)
    x2 = a.multiply(x, x)
    if a.compare(x, a.rational(1, 1 << 24)) <= 0:
        upper = a.divide(x2, two)
        x4 = a.multiply(x2, x2)
        lower = a.subtract(upper, a.divide(x4, a.rational(12)))
        return Interval(lower, upper)
    term, lower_cosh = one, one
    for n in range(1, 25):
        term = a.divide(a.multiply(term, x2), a.rational((2 * n - 1) * (2 * n)))
        lower_cosh = a.add(lower_cosh, term)
    omitted = a.divide(a.multiply(term, x2), a.rational(49 * 50))
    ratio = a.divide(x2, a.rational(51 * 52))
    upper_cosh = a.add(lower_cosh, a.divide(omitted, a.subtract(one, ratio)))
    k = _binade(lower_cosh, a)
    scale = a.rational(1 << k)
    y_lower = a.divide(lower_cosh, scale)
    y_upper = a.divide(upper_cosh, scale)
    lo = _log_positive_interval(y_lower, a)
    hi = _log_positive_interval(y_upper, a)
    if k == 0:
        return Interval(lo.lower, hi.upper)
    log_two = _log_positive_interval(two, a)
    multiplier = a.rational(k)
    return Interval(a.add(a.multiply(multiplier, log_two.lower), lo.lower),
                    a.add(a.multiply(multiplier, log_two.upper), hi.upper))
