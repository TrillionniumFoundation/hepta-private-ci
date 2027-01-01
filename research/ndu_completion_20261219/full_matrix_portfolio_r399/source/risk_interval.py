"""Exact outward NDU risk intervals for a declared mean/second/variance triple.
This module supplies conditional arithmetic, not a physical joint-law admission.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isqrt

from joint_moment_state import Evaluation, Work

MAX_PRECISION_BITS = 64
MAX_INTEGER_BITS = 512


@dataclass(frozen=True)
class RiskInterval:
    mean: F
    variance: F
    beta: F
    delta: F
    precision_bits: int
    sqrt_lower: F
    sqrt_upper: F
    value_lower: F
    value_upper: F
    width_upper_bound: F


def _integer(value, journal, label):
    journal["integer_step"] = label
    journal["integer_operand"] = str(value)
    if type(value) is not int or value < 0 or value.bit_length() > MAX_INTEGER_BITS:
        raise ValueError("nonnegative root integer bit bound")
    journal["maximum_root_integer_bits"] = max(
        journal["maximum_root_integer_bits"], value.bit_length())
    return value


def risk_interval(evaluation, beta, delta, precision_bits, journal):
    """Enclose F=mean-beta*delta*(sqrt(1+variance/delta)-1) by rationals."""
    with Work(journal, "outward_risk_interval") as work:
        journal.update(schema="hepta.outward-risk-interval.v1", root_witness={},
                       maximum_root_integer_bits=0, integer_step=None,
                       integer_operand=None, conditional_on_valid_evaluation=True,
                       joint_law_witness_checked=False, variance_clamped=False,
                       completed_fraction_stages={})
        stages = journal["completed_fraction_stages"]
        if type(evaluation) is not Evaluation:
            raise ValueError("exact Evaluation required")
        if type(precision_bits) is not int or not 1 <= precision_bits <= MAX_PRECISION_BITS:
            raise ValueError("precision bit bound")
        for value in (evaluation.mean, evaluation.second, evaluation.variance, beta, delta):
            work.number(value)
        if not 0 <= beta <= 4 or not 0 < delta <= 4:
            raise ValueError("beta or delta outside fixed support")
        if evaluation.variance < 0:
            raise ValueError("negative variance")
        square = work.op("mul", evaluation.mean, evaluation.mean)
        stages["mean_square"] = str(square)
        actual_variance = work.op("sub", evaluation.second, square)
        stages["recomputed_variance"] = str(actual_variance)
        if actual_variance != evaluation.variance:
            raise ValueError("inconsistent evaluation moments")
        ratio = work.op("div", evaluation.variance, delta)
        stages["variance_over_delta"] = str(ratio)
        radicand = work.op("add", F(1), ratio)
        stages["radicand"] = str(radicand)
        scale = 1 << precision_bits
        witness = journal["root_witness"]
        witness.update(precision_bits=precision_bits, scale=scale,
                       numerator=str(radicand.numerator),
                       denominator=str(radicand.denominator))
        scaled_numerator = _integer(
            radicand.numerator << (2 * precision_bits), journal, "scaled_numerator")
        witness["scaled_numerator"] = str(scaled_numerator)
        operand = _integer(
            scaled_numerator // radicand.denominator, journal, "isqrt_operand")
        witness["isqrt_operand"] = str(operand)
        floor = _integer(isqrt(operand), journal, "isqrt_floor")
        witness["floor"] = str(floor)
        lower_square = _integer(
            floor * floor * radicand.denominator, journal, "lower_square_product")
        witness["lower_square_product"] = str(lower_square)
        exact = lower_square == scaled_numerator
        upper_numerator = _integer(
            floor if exact else floor + 1, journal, "upper_numerator")
        witness["upper_numerator"] = str(upper_numerator)
        upper_square = _integer(
            upper_numerator * upper_numerator * radicand.denominator,
            journal, "upper_square_product")
        witness["upper_square_product"] = str(upper_square)
        if not (lower_square <= scaled_numerator <= upper_square):
            raise ValueError("root square enclosure")
        if not exact and not scaled_numerator < upper_square:
            raise ValueError("strict upper root enclosure")
        witness["exact_square"] = exact
        lower = work.number(F(floor, scale))
        upper = work.number(F(upper_numerator, scale))
        stages["sqrt_lower"] = str(lower)
        stages["sqrt_upper"] = str(upper)
        coefficient = work.op("mul", beta, delta)
        stages["risk_coefficient"] = str(coefficient)
        lower_penalty = work.op("mul", coefficient, work.op("sub", lower, F(1)))
        stages["lower_penalty"] = str(lower_penalty)
        upper_penalty = work.op("mul", coefficient, work.op("sub", upper, F(1)))
        stages["upper_penalty"] = str(upper_penalty)
        value_lower = work.op("sub", evaluation.mean, upper_penalty)
        stages["value_lower"] = str(value_lower)
        value_upper = work.op("sub", evaluation.mean, lower_penalty)
        stages["value_upper"] = str(value_upper)
        width_bound = work.op("div", coefficient, F(scale))
        stages["width_upper_bound"] = str(width_bound)
        actual_width = work.op("sub", value_upper, value_lower)
        stages["actual_width"] = str(actual_width)
        if not 0 <= actual_width <= width_bound:
            raise ValueError("outward value width bound")
        journal["integer_step"] = None
        journal["integer_operand"] = None
        return work.finish(RiskInterval(
            evaluation.mean, evaluation.variance, beta, delta, precision_bits,
            lower, upper, value_lower, value_upper, width_bound))
