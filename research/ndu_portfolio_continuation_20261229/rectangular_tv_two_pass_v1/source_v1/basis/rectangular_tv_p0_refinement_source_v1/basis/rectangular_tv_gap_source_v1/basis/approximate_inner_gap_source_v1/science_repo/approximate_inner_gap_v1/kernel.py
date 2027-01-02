"""Exact global upper-gap bound for one declared complete fixed model."""

from fractions import Fraction

from .contract import GapResult, VertexRecord, validate
from .work import GapError, GapWork, calculate, compare


def compute_gap(value, *, work):
    if type(work) is not GapWork:
        raise GapError("WORK_TYPE")
    work.claim()
    try:
        work.check("entry")
        k = validate(value, work)
        zero, one = Fraction(0), Fraction(1)
        scaled_floor = calculate(work, "mul", Fraction(k), value.epsilon, "K_epsilon")
        radius = calculate(work, "sub", one, scaled_floor, "radius")
        corner = calculate(work, "add", value.epsilon, radius, "corner")
        vertices = []
        support, maximizing = None, None
        for j in range(k):
            point, directions, chosen, products, sums = [], [], [], [], []
            total = zero
            for i in range(k):
                vertex_coordinate = corner if i == j else value.epsilon
                direction = calculate(work, "sub", vertex_coordinate, value.weights[i],
                                      f"vertex/{j}/direction/{i}")
                sign = compare(work, direction, zero, f"vertex/{j}/sign/{i}")
                gradient = value.gradient_upper[i] if sign >= 0 else value.gradient_lower[i]
                product = calculate(work, "mul", gradient, direction,
                                    f"vertex/{j}/product/{i}")
                total = calculate(work, "add", total, product, f"vertex/{j}/sum/{i}")
                point.append(vertex_coordinate)
                directions.append(direction)
                chosen.append(gradient)
                products.append(product)
                sums.append(total)
            vertices.append(VertexRecord(j, tuple(point), tuple(directions),
                                         tuple(chosen), tuple(products), tuple(sums)))
            if support is None:
                support, maximizing = total, j
            elif compare(work, total, support, f"vertex/{j}/maximum") > 0:
                support, maximizing = total, j
        if compare(work, support, zero, "support_nonnegative") < 0:
            raise GapError("INCONSISTENT_SUPPORT")
        uncapped = calculate(work, "add", value.model_value_upper, support, "upper_uncapped")
        upper = uncapped if compare(work, uncapped, zero, "upper_cap") <= 0 else zero
        inner = calculate(work, "sub", value.model_value_upper, value.value_lower, "inner_error")
        gap = calculate(work, "sub", upper, value.value_lower, "gap")
        if compare(work, gap, zero, "gap_nonnegative") < 0:
            raise GapError("INCONSISTENT_GAP")
        if compare(work, gap, value.payoff_range, "gap_range") > 0:
            raise GapError("INCONSISTENT_GAP")
        result = GapResult(value, radius, tuple(vertices), maximizing, support,
                           uncapped, upper, inner, gap)
        work.provisional_result = result
        work.check("final")
        work.status = "RETURNED"
        work.public_returns = 1
        return result
    except BaseException as primary:
        work.fail(primary)
        raise
