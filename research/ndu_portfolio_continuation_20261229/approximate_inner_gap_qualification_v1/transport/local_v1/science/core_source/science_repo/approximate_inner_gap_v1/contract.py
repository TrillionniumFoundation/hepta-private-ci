"""Exact signed simplex-gap input; caller labels are declarations only."""

from dataclasses import dataclass
from fractions import Fraction

from .work import GapError, calculate, compare, fraction_input


@dataclass(frozen=True)
class CallerScope:
    task_id: str
    law_id: str
    model_id: str
    fee_id: str
    point_id: str
    epoch: int


@dataclass(frozen=True)
class GapInput:
    scope: CallerScope
    payoff_range: Fraction
    epsilon: Fraction
    weights: tuple
    value_lower: Fraction
    model_value_upper: Fraction
    gradient_lower: tuple
    gradient_upper: tuple


@dataclass(frozen=True)
class VertexRecord:
    index: int
    vertex: tuple
    directions: tuple
    selected_gradient: tuple
    products: tuple
    cumulative: tuple


@dataclass(frozen=True)
class GapResult:
    source: GapInput
    radius: Fraction
    vertices: tuple
    maximizing_vertex: int
    support_upper: Fraction
    uncapped_value_upper: Fraction
    value_upper: Fraction
    inner_error_upper: Fraction
    gap_upper: Fraction
    execution_permission: str = "DENY_ALL"
    calibration_coverage: object = None
    physical_cost: object = None
    physical_model_feasibility: object = None


def validate(value, work):
    def schema():
        if type(value) is not GapInput or type(value.scope) is not CallerScope:
            raise GapError("INPUT_TYPE")
        scope = value.scope
        for label in (scope.task_id, scope.law_id, scope.model_id,
                      scope.fee_id, scope.point_id):
            if type(label) is not str or not 1 <= len(label) <= 64:
                raise GapError("SCOPE")
            if not label.isascii() or any(ord(c) < 33 or ord(c) > 126 for c in label):
                raise GapError("SCOPE")
        if type(scope.epoch) is not int or not 0 <= scope.epoch < 2**64:
            raise GapError("SCOPE")
        rows = (value.weights, value.gradient_lower, value.gradient_upper)
        if any(type(row) is not tuple for row in rows):
            raise GapError("SHAPE")
        k = len(value.weights)
        if not 1 <= k <= 4 or any(len(row) != k for row in rows):
            raise GapError("SHAPE")
        return k

    k = work.perform("admit", "schema", schema)
    scalars = (("M", value.payoff_range), ("epsilon", value.epsilon),
               ("L", value.value_lower), ("U0", value.model_value_upper))
    for name, number in scalars:
        fraction_input(work, name, number)
    for i in range(k):
        for name, row in (("w", value.weights), ("g_low", value.gradient_lower),
                          ("g_high", value.gradient_upper)):
            fraction_input(work, f"{name}/{i}", row[i])
    zero, one = Fraction(0), Fraction(1)
    if compare(work, value.payoff_range, zero, "M_positive") <= 0:
        raise GapError("M_POSITIVE")
    if compare(work, value.epsilon, zero, "epsilon_nonnegative") < 0:
        raise GapError("EPSILON")
    if compare(work, value.epsilon, Fraction(1, k), "epsilon_cap") > 0:
        raise GapError("EPSILON")
    negative_m = calculate(work, "mul", value.payoff_range, -one, "negative_M")
    if compare(work, value.value_lower, negative_m, "L_floor") < 0:
        raise GapError("VALUE_RANGE")
    if compare(work, value.value_lower, value.model_value_upper, "L_U0") > 0:
        raise GapError("VALUE_ORDER")
    if compare(work, value.model_value_upper, zero, "U0_ceiling") > 0:
        raise GapError("VALUE_RANGE")
    total = zero
    for i in range(k):
        if compare(work, value.weights[i], value.epsilon, f"weight_floor/{i}") < 0:
            raise GapError("WEIGHT_DOMAIN")
        if compare(work, value.gradient_lower[i], value.gradient_upper[i], f"gradient_order/{i}") > 0:
            raise GapError("GRADIENT_ORDER")
        total = calculate(work, "add", total, value.weights[i], f"weight_sum/{i}")
    if compare(work, total, one, "weight_sum_one") != 0:
        raise GapError("WEIGHT_SUM")
    work.admitted_input = value
    return k
