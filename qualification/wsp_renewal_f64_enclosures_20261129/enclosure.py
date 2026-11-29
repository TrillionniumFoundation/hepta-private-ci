"""Uniform stored binary64 dot bounds with four rounding modes and optional FTZ/DAZ.

Pure rational mathematics, not model/source/hardware authentication. The frozen
RN/gradual-underflow trial is unchanged. This module performs no optimizer or
network evaluation.
"""
from fractions import Fraction as F
import math

WIDTH, ROWS, OPERATIONS = 49, 3, 98
UNIT = F(1, 1 << 52)
NORMAL_MIN = F(1, 1 << 1022)
DENOMINATOR = 1 - OPERATIONS * UNIT
GAMMA = OPERATIONS * UNIT / DENOMINATOR
MAX_FINITE = F.from_float(float.fromhex("0x1.fffffffffffffp+1023"))


def word(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("represented binary64 input required")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("finite represented input required")
    return F.from_float(value)


def enclose(parent_q, hidden):
    """Return exact uniform enclosures over 4||delta||^2 <= ||Q0||^2.

    The source operation contract is 49 stored binary64 products followed by a
    sum that uses each product once, with at most 98 rounded operations total.
    Every operation may use any of the four ordinary IEEE rounding modes, and
    may optionally flush subnormal inputs or outputs. Exceptions must not abort
    the computation. Every intermediate must satisfy the finite-range gate.

    This encloses Q scores only. Actual frozen terminal-score bytes, B/H/source
    identity and final serialized-weight radius remain separate obligations.
    """
    if len(parent_q) != ROWS or any(len(row) != WIDTH for row in parent_q):
        raise ValueError("three by49 parent profile required")
    if len(hidden) != WIDTH:
        raise ValueError("49 hidden words required")
    h = [word(v) for v in hidden]
    if h[-1] != 1 or any(abs(v) > 1 for v in h):
        raise ValueError("tanh48 plus exact bias1 profile required")
    q = [[word(v) for v in row] for row in parent_q]
    radius_upper = sum((abs(v) for row in q for v in row), F(0)) / 2
    radius_squared = sum((v*v for row in q for v in row), F(0)) / 4
    h_l1 = sum(map(abs, h), F(0))
    bounds = []
    for row in q:
        products = [a*b for a,b in zip(row,h)]
        absolute_sum_upper = sum(map(abs, products), F(0)) + radius_upper*h_l1
        input_flush_upper = (
            NORMAL_MIN*(sum(map(abs, row), F(0)) + WIDTH*radius_upper + h_l1)
            + WIDTH*NORMAL_MIN*NORMAL_MIN
        )
        # An addition can lose two subnormal operands to DAZ and one result to
        # FTZ. (3+2*UNIT)*NORMAL_MIN is below the chosen 4*NORMAL_MIN.
        error = GAMMA*absolute_sum_upper + (
            input_flush_upper + 4*OPERATIONS*NORMAL_MIN
        ) / DENOMINATOR
        if absolute_sum_upper + error >= MAX_FINITE:
            raise OverflowError("uniform finite intermediate range unproved")
        bounds.append(dict(anchor=sum(products, F(0)), error=error,
            absolute_sum_upper=absolute_sum_upper,
            initial_input_flush_upper=input_flush_upper))
    return dict(rows=bounds, radius_l1_upper=radius_upper,
        radius_squared=radius_squared, operations_bound=OPERATIONS,
        source_operation_contract_required=True, hardware_authenticated=False,
        terminal_scores_enclosed=False, candidate_validated=False)
