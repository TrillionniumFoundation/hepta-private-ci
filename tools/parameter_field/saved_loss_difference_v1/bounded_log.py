"""Rigorous common-dyadic Horner logarithm intervals; no floating log/exp."""
from dataclasses import dataclass
from fractions import Fraction
from tools.parameter_field.hierarchical_probability_v1.arithmetic import ZERO, ONE, require
from .meter import MeteredBudget


@dataclass(frozen=True)
class LogTable:
    precision: int
    terms: int
    scale: int
    coefficients: tuple
    tail_exact: Fraction
    tail_upper: Fraction
    width_bound: Fraction


def _round(value, table, upward, budget):
    require(value >= ZERO, "nonnegative directed logarithm state")
    scaled = budget.mul(value, table.scale)
    quotient, remainder = budget.integer_divmod(scaled.numerator, scaled.denominator)
    if upward and remainder:
        quotient = budget.add(quotient, ONE).numerator
    return budget.div(quotient, table.scale)


def _pair(value, scale, budget):
    require(value >= ZERO, "nonnegative pair input")
    scaled = budget.mul(value, scale)
    quotient, remainder = budget.integer_divmod(scaled.numerator, scaled.denominator)
    low = budget.div(quotient, scale)
    high = budget.div(budget.add(quotient, ONE), scale) if remainder else low
    return low, high


def prepare_table(precision, terms, budget):
    require(isinstance(budget, MeteredBudget), "metered original Budget required")
    require(type(precision) is int and 4 <= precision <= 128, "log precision")
    require(type(terms) is int and 1 <= terms <= 64, "finite series terms")
    scale = budget.integer_shift(1, precision)
    coefficients = tuple(_pair(budget.div(ONE, 2*n+1), scale, budget)
                         for n in range(terms))
    power = ONE
    for _ in range(2*terms+1):
        power = budget.mul(power, 3)
    denominator = budget.mul(budget.mul(4, 2*terms+1), power)
    tail = budget.div(9, denominator)
    tail_upper = _pair(tail, scale, budget)[1]
    width = budget.add(budget.div(16, scale), tail)
    return LogTable(precision, terms, scale, coefficients, tail, tail_upper, width)


def unit_log_interval(mantissa, table, budget):
    mantissa = budget.value(mantissa)
    require(budget.compare(mantissa, ONE) >= 0 and budget.compare(mantissa, 2) <= 0,
            "unit log mantissa in [1,2]")
    if mantissa == ONE:
        return ZERO, ZERO
    z = budget.div(budget.sub(mantissa, ONE), budget.add(mantissa, ONE))
    zlo, zhi = _pair(z, table.scale, budget)
    qlo = _round(budget.mul(zlo, zlo), table, False, budget)
    qhi = _round(budget.mul(zhi, zhi), table, True, budget)
    low, high = table.coefficients[-1]
    for index in range(table.terms-2, -1, -1):
        alo, ahi = table.coefficients[index]
        low = budget.add(alo, _round(budget.mul(qlo, low), table, False, budget))
        high = budget.add(ahi, _round(budget.mul(qhi, high), table, True, budget))
    low = budget.mul(2, _round(budget.mul(zlo, low), table, False, budget))
    high = budget.add(budget.mul(2, _round(budget.mul(zhi, high), table, True, budget)),
                      table.tail_upper)
    require(budget.compare(low, high) <= 0 and
            budget.compare(budget.sub(high, low), table.width_bound) <= 0,
            "log interval invariant")
    return low, high


def binary_reduce(ratio, maximum_exponent, budget):
    ratio = budget.value(ratio)
    require(ratio > ZERO, "positive logarithm ratio")
    require(type(maximum_exponent) is int and 1 <= maximum_exponent <= 256,
            "bounded binary exponent profile")
    numerator, denominator = ratio.numerator, ratio.denominator
    exponent = budget.integer_bit_length(numerator)-budget.integer_bit_length(denominator)
    require(abs(exponent) <= maximum_exponent+1, "ratio exponent outside profile")
    if exponent >= 0:
        comparison = budget.compare(numerator, budget.integer_shift(denominator, exponent))
    else:
        comparison = budget.compare(budget.integer_shift(numerator, -exponent), denominator)
    if comparison < 0:
        exponent -= 1
    require(abs(exponent) <= maximum_exponent, "ratio exponent outside profile")
    if exponent >= 0:
        mantissa = budget.div(numerator, budget.integer_shift(denominator, exponent))
    else:
        mantissa = budget.div(budget.integer_shift(numerator, -exponent), denominator)
    require(ONE <= mantissa < 2, "binary reduction invariant")
    return exponent, mantissa


def log_ratio_parts(ratio, table, maximum_exponent, budget):
    exponent, mantissa = binary_reduce(ratio, maximum_exponent, budget)
    low, high = unit_log_interval(mantissa, table, budget)
    return exponent, low, high

