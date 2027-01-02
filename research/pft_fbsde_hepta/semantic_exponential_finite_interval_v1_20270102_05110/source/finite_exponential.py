"""Finite rational enclosure of exp(-a); no libm, tables, or truncation shortcut."""
from fractions import Fraction as F

from finite_common import (
    Interval, ZERO, ONE, TWO, WORK_BITS, MAX_SERIES_TERMS, bits, budget_only,
)


def exp_negative_bounds(a, target_width, budget):
    b = budget_only(budget)
    b.number(a)
    b.number(target_width)
    b.check(b.cmp(a, ZERO) >= 0, "negative_exp_argument")
    b.check(b.cmp(target_width, ZERO) > 0, "nonpositive_target_width")
    if b.cmp(a, ZERO) == 0:
        return {"interval": Interval(ONE, ONE), "order": 0, "tail": ZERO,
                "target_width": target_width, "budget": b.record()}
    width_order = 1 + target_width.denominator.bit_length()
    order = max(1, b.ceil(b.mul(F(6), a)), width_order)
    b.check(order <= MAX_SERIES_TERMS, "series_order_admission", "budget",
            {"requested_order": order, "maximum_order": MAX_SERIES_TERMS})
    # P=max(a numerator, a denominator,1); this bounds a common-denominator sum.
    pbits = max(abs(a.numerator).bit_length(), a.denominator.bit_length(), 1)
    endpoint_bit_bound = 4 + (order + 1).bit_length() + order * (pbits + order.bit_length())
    b.check(endpoint_bit_bound <= WORK_BITS, "series_bit_admission", "budget",
            {"requested_endpoint_bits": endpoint_bit_bound, "maximum_bits": WORK_BITS})
    term, partial = ONE, ONE
    for j in range(1, order):
        term = b.div(b.mul(term, a), b.fraction(j))
        partial = b.add(partial, term)
    next_term = b.div(b.mul(term, a), b.fraction(order))
    tail = b.mul(TWO, next_term)
    lower = b.div(ONE, b.add(partial, tail))
    upper = b.div(ONE, partial)
    b.check(b.cmp(lower, ZERO) > 0 and b.cmp(upper, ONE) <= 0, "exp_endpoint_domain")
    b.check(b.cmp(b.sub(upper, lower), target_width) <= 0, "exp_width_not_proven", "numeric")
    return {"interval": Interval(lower, upper), "order": order, "tail": tail,
            "target_width": target_width, "endpoint_bit_bound": endpoint_bit_bound,
            "budget": b.record()}
