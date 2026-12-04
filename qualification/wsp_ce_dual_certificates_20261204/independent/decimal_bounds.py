"""Independent 150-digit outward intervals using documented Decimal primitives."""
from decimal import (Context, Decimal, ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN,
                     InvalidOperation, DivisionByZero, Overflow, Underflow, FloatOperation)

PRECISION = 150
ZERO, ONE = Decimal(0), Decimal(1)


def context(rounding):
    result = Context(prec=PRECISION, rounding=rounding, Emin=-999999999, Emax=999999999)
    for signal in (InvalidOperation, DivisionByZero, Overflow, Underflow, FloatOperation):
        result.traps[signal] = True
    return result


DOWN, UP, NEAREST = context(ROUND_FLOOR), context(ROUND_CEILING), context(ROUND_HALF_EVEN)


def fraction_interval(numerator, denominator):
    if not isinstance(numerator, int) or not isinstance(denominator, int) or denominator <= 0:
        raise ValueError('exact integer rational with positive denominator required')
    n, d = Decimal(numerator), Decimal(denominator)
    return DOWN.divide(n, d), UP.divide(n, d)


def plus(left, right):
    return DOWN.add(left[0], right[0]), UP.add(left[1], right[1])


def minus(left, right):
    return DOWN.subtract(left[0], right[1]), UP.subtract(left[1], right[0])


def divide_positive_integer(interval, denominator):
    if denominator <= 0 or not isinstance(denominator, int):
        raise ValueError('positive integer divisor required')
    d = Decimal(denominator)
    return DOWN.divide(interval[0], d), UP.divide(interval[1], d)


def multiply_integer(interval, integer):
    if not isinstance(integer, int):
        raise ValueError('integer multiplier required')
    d = Decimal(integer)
    if integer >= 0:
        return DOWN.multiply(interval[0], d), UP.multiply(interval[1], d)
    return DOWN.multiply(interval[1], d), UP.multiply(interval[0], d)


def negate(interval):
    return interval[1].copy_negate(), interval[0].copy_negate()


def logarithm(interval):
    lower, upper = interval
    if not ZERO < lower <= upper:
        raise ValueError('positive ordered log interval required')
    if lower == upper == ONE:
        return ZERO, ZERO
    first = lower.ln(context=NEAREST)
    second = first if lower == upper else upper.ln(context=NEAREST)
    lo, hi = first.next_minus(context=NEAREST), second.next_plus(context=NEAREST)
    assert lo.is_finite() and hi.is_finite() and lo <= hi
    return lo, hi


def exp_negative_rational(numerator, denominator):
    if numerator < 0 or denominator <= 0:
        raise ValueError('nonnegative t and positive denominator required')
    if numerator == 0:
        return ONE, ONE
    lower, upper = fraction_interval(-numerator, denominator)
    first = lower.exp(context=NEAREST)
    second = first if lower == upper else upper.exp(context=NEAREST)
    lo = max(ZERO, first.next_minus(context=NEAREST))
    hi = min(ONE, second.next_plus(context=NEAREST))
    assert lo.is_finite() and hi.is_finite() and lo <= hi
    return lo, hi


def ce_interval(logit_integers, denominator, label):
    if denominator <= 0 or not 0 <= label < len(logit_integers):
        raise ValueError('invalid exact logit row')
    maximum = max(logit_integers)
    total = (ZERO, ZERO)
    for value in logit_integers:
        total = plus(total, exp_negative_rational(maximum-value, denominator))
    assert total[0] >= ONE
    return plus(logarithm(total), fraction_interval(maximum-logit_integers[label], denominator))


def decimal_ratio(value):
    if not value.is_finite():
        raise ValueError('finite Decimal required')
    sign, digits, exponent = value.as_tuple()
    coefficient = 0
    for digit in digits:
        coefficient = coefficient*10 + digit
    if sign:
        coefficient = -coefficient
    if coefficient == 0:
        return 0, 1
    if exponent >= 0:
        return coefficient * 10 ** exponent, 1
    return coefficient, 10 ** (-exponent)


def inside_binary_grid(interval, endpoints, bits):
    low, high = map(int, endpoints)
    if low > high:
        raise ValueError('unordered binary grid interval')
    a, b = decimal_ratio(interval[0]), decimal_ratio(interval[1])
    return a[0]*(1 << bits) >= low*a[1] and b[0]*(1 << bits) <= high*b[1]


def synthetic_controls():
    assert fraction_interval(-1, 8) == (Decimal('-0.125'), Decimal('-0.125'))
    assert exp_negative_rational(0, 1) == (ONE, ONE)
    assert logarithm((ONE, ONE)) == (ZERO, ZERO)
    third = fraction_interval(1, 3)
    assert decimal_ratio(third[0])[0]*3 <= decimal_ratio(third[0])[1]
    assert decimal_ratio(third[1])[0]*3 >= decimal_ratio(third[1])[1]
    assert negate(third) == (third[1].copy_negate(), third[0].copy_negate())
    assert multiply_integer(third, -3)[0] <= Decimal(-1) <= multiply_integer(third, -3)[1]
    for numerator, denominator in ((1,10),(1,1),(2,1),(100,1)):
        exponential = exp_negative_rational(numerator, denominator)
        recovered = logarithm(exponential)
        target = fraction_interval(-numerator, denominator)
        assert recovered[0] <= target[0] <= target[1] <= recovered[1]
    assert inside_binary_grid(fraction_interval(1, 2), [1,1], 1)
    assert not inside_binary_grid(fraction_interval(1,2), [0,0], 1)
    rejected = 0
    for function, args in ((fraction_interval,(1,0)),(logarithm,((ZERO,ONE),)),
                           (exp_negative_rational,(-1,1)),(inside_binary_grid,((ZERO,ONE),[2,1],1))):
        try:
            function(*args)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError('negative arithmetic control accepted')
    return {'positive_controls':13,'negative_controls':rejected,'precision':PRECISION,
            'exp_ln_semantics':'correctly rounded HALF_EVEN then next_minus/next_plus',
            'ambient_context_arithmetic_used':False}
