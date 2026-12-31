"""Outward transcendental enclosures using positive rational series only."""
from math import isqrt
from .arithmetic import NORMAL_BITS, RAW_BITS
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


def _series_product(left, right, a):
    w = a.work
    w.begin("series_multiply")
    a._int(left, NORMAL_BITS)
    a._int(right, NORMAL_BITS)
    if abs(left).bit_length() + abs(right).bit_length() > RAW_BITS:
        w.fail("RAW_BITS")
    result = left * right
    a._int(result, NORMAL_BITS)
    w.done()
    return result


def _series_sum(left, right, a):
    w = a.work
    w.begin("series_add")
    a._int(left, NORMAL_BITS)
    a._int(right, NORMAL_BITS)
    if max(abs(left).bit_length(), abs(right).bit_length()) + 1 > RAW_BITS:
        w.fail("RAW_BITS")
    result = left + right
    a._int(result, NORMAL_BITS)
    w.done()
    return result


def _series_quotient(numerator, denominator, a):
    w = a.work
    w.begin("series_quotient")
    a._int(numerator, NORMAL_BITS)
    a._int(denominator, NORMAL_BITS)
    if numerator < 0 or denominator <= 0:
        w.fail("SERIES_DIVISION_DOMAIN")
    result, remainder = divmod(numerator, denominator)
    if remainder != 0:
        w.fail("SERIES_NOT_EXACT")
    a._int(result, NORMAL_BITS)
    w.done()
    return result


def _series_gap(left, right, a):
    w = a.work
    w.begin("series_gap")
    a._int(left, NORMAL_BITS)
    a._int(right, NORMAL_BITS)
    if not 0 <= right < left:
        w.fail("LOG_TAIL_DOMAIN")
    result = left - right
    a._int(result, NORMAL_BITS)
    w.done()
    return result


def _log_positive_interval(y, a):
    one = a.rational(1)
    a.work.check(a.compare(y, one) >= 0, "LOG_DOMAIN")
    a.work.check(a.compare(y, a.rational(5, 2)) <= 0, "LOG_BIN_DOMAIN")
    t = a.divide(a.subtract(y, one), a.add(y, one))
    n, d = t.numerator, t.denominator
    n2 = _series_product(n, n, a)
    d2 = _series_product(d, d, a)
    common = 1
    for odd in range(1, 82, 2):
        common = _series_product(common, odd, a)
    polynomial = _series_quotient(common, 81, a)
    power_d, power_n = 1, n
    for j in range(39, -1, -1):
        power_d = _series_product(power_d, d2, a)
        coefficient = _series_quotient(common, 2 * j + 1, a)
        polynomial = _series_sum(
            _series_product(polynomial, n2, a),
            _series_product(coefficient, power_d, a), a)
        power_n = _series_product(power_n, n2, a)
    lower_n = _series_product(2, _series_product(n, polynomial, a), a)
    lower_d = _series_product(_series_product(common, d, a), power_d, a)
    lower = a.rational(lower_n, lower_d)
    gap = _series_gap(d2, n2, a)
    tail_n = _series_product(2, _series_product(power_n, n2, a), a)
    tail_factor = _series_product(83, gap, a)
    upper_n = _series_sum(
        _series_product(lower_n, tail_factor, a),
        _series_product(tail_n, common, a), a)
    upper_d = _series_product(lower_d, tail_factor, a)
    return Interval(lower, a.rational(upper_n, upper_d))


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
