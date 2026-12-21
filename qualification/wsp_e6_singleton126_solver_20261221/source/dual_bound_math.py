"""Exact sufficient contradictions for a fixed weighted row family; no solver."""
from fractions import Fraction as F


def positive_part(value):
    value = F(value)
    return max(F(0), value)


def add_form(destination, h, weights):
    """Distributive aggregation of row coefficients, never a model/head value."""
    assert len(destination) == 147 and len(h) == 49 and len(weights) == 3
    terms = 0
    for action, weight in enumerate(weights):
        if weight:
            for coordinate, value in enumerate(h):
                destination[49 * action + coordinate] += weight * value
                terms += 1
    return terms


def support_checks(c, d, parent, eta, radius_squared, lower_dual, upper_dual):
    """Use three predeclared upper bounds for the SAME original real domain."""
    assert len(c) == len(parent) == len(lower_dual) == len(upper_dual) == 147
    assert eta > 0 and radius_squared >= 0
    center = sum((x * y for x, y in zip(c, parent)), F(0))
    residual = d - center
    l1 = sum(map(abs, c), F(0))
    norm2 = sum((x * x for x in c), F(0))
    box_excess = residual - eta * l1
    ball_gap = residual * residual - radius_squared * norm2
    u = [positive_part(upper) - positive_part(lower)
         for lower, upper in zip(lower_dual, upper_dual)]
    v = [x - y for x, y in zip(c, u)]
    u_l1 = sum(map(abs, u), F(0))
    v_norm2 = sum((x * x for x in v), F(0))
    t = residual - eta * u_l1
    split_gap = t * t - radius_squared * v_norm2
    checks = {
        "box_only": {"strict_excess_exact": str(box_excess),
                     "contradiction": box_excess > 0},
        "R4_only": {"positive_side_exact": str(residual),
                    "squared_gap_exact": str(ball_gap),
                    "contradiction": residual > 0 and ball_gap > 0},
        "fixed_dual_split": {"positive_side_exact": str(t),
                             "squared_gap_exact": str(split_gap),
                             "contradiction": t > 0 and split_gap > 0},
    }
    details = dict(c=[str(x) for x in c], d=str(d), parent=[str(x) for x in parent],
                   eta=str(eta), radius_squared=str(radius_squared),
                   center_dot=str(center), c_l1=str(l1), c_norm_squared=str(norm2),
                   u=[str(x) for x in u], v=[str(x) for x in v],
                   u_l1=str(u_l1), v_norm_squared=str(v_norm2), checks=checks)
    return checks, details
