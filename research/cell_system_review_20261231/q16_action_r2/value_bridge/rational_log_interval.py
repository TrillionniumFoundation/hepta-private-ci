"""Directed integer bounds for log(n/d), scaled by 2**128.

This is a Python integer reference, not an HIA implementation. No float,
Decimal, random draw, learned parameter or external process is used here.
"""
SCALE = 1 << 128
TERMS = 48
MAX_INPUT_BITS = 4096


def ceil_div(n, d):
    return -((-n) // d)


def multiply_nonnegative(a, b):
    assert 0 <= a[0] <= a[1] and 0 <= b[0] <= b[1]
    return a[0] * b[0] // SCALE, ceil_div(a[1] * b[1], SCALE)


def atanh_series(n, d):
    """Enclose 2*atanh(t) for exact rational 0 <= t=n/d <= 1/3."""
    assert type(n) is int and type(d) is int and 0 <= 3*n <= d and d > 0
    if n == 0:
        return 0, 0
    power = (SCALE*n//d, ceil_div(SCALE*n, d))
    square = multiply_nonnegative(power, power)
    low = high = 0
    for k in range(TERMS):
        odd = 2*k+1
        low += 2*power[0]//odd
        high += ceil_div(2*power[1], odd)
        if k+1 < TERMS:
            power = multiply_nonnegative(power, square)
    remainder = ceil_div(9*SCALE, 4*(2*TERMS+1)*3**(2*TERMS+1))
    return low, high+remainder


LOG2 = atanh_series(1, 3)


def log_ratio(n, d):
    if type(n) is not int or type(d) is not int or min(n, d) <= 0:
        raise ValueError('positive integer numerator and denominator required')
    if max(n.bit_length(), d.bit_length()) > MAX_INPUT_BITS:
        raise ValueError('input bit budget exceeded')
    if n == d:
        return 0, 0
    exponent = n.bit_length()-d.bit_length()
    if (n < (d << exponent) if exponent >= 0 else (n << -exponent) < d):
        exponent -= 1
    sn, sd = (n, d << exponent) if exponent >= 0 else (n << -exponent, d)
    assert sd <= sn < 2*sd
    lower, upper = atanh_series(sn-sd, sn+sd)
    if exponent >= 0:
        return lower+exponent*LOG2[0], upper+exponent*LOG2[1]
    return lower+exponent*LOG2[1], upper+exponent*LOG2[0]


def weighted_sum(intervals, weights):
    """Weights are exact nonnegative fractions (numerator, denominator).

    Negative log endpoints are rounded with signed floor/ceil, not truncation.
    Returns a bound on SCALE times the weighted sum.
    """
    if len(intervals) != len(weights):
        raise ValueError('weight count differs')
    low = high = 0
    for (a, b), (n, d) in zip(intervals, weights):
        if not (type(a) is int and type(b) is int and type(n) is int
                and type(d) is int and 0 <= n and d > 0 and a <= b):
            raise ValueError('invalid interval or nonnegative weight')
        low += a*n//d
        high += ceil_div(b*n, d)
    return low, high
