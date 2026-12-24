"""Source only: exact bounded-LP certificates, without running an optimizer."""
from fractions import Fraction as F
from exact_cost import DIM, need, record, vector


def dot(a, b):
    return sum((x * y for x, y in zip(vector(a), vector(b))), F(0))


def problem(g0, g1, g2, cost, radius, margins):
    vectors = tuple(vector(g) for g in (g0, g1, g2, cost))
    need(type(radius) is F and radius > 0, "positive_exact_radius")
    need(type(margins) in (list, tuple) and len(margins) == 3
         and all(type(m) is F and m >= 0 for m in margins), "nonnegative_margins")
    return vectors[0], (vectors[1], vectors[2], tuple(-v for v in vectors[3]))


def multipliers(values):
    need(type(values) in (list, tuple) and len(values) == 3
         and all(type(v) is F and v >= 0 for v in values), "nonnegative_dual")
    return tuple(values)


def certificate(g0, g1, g2, cost, radius, margins, primal, dual):
    objective, normals = problem(g0, g1, g2, cost, radius, margins)
    point, weights = vector(primal), multipliers(dual)
    need(max(abs(v) for v in point) <= radius, "primal_box")
    products = tuple(dot(row, point) for row in normals)
    need(all(value >= limit for value, limit in zip(products, margins)), "primal_margins")
    combined = tuple(objective[j] + sum((weights[i] * normals[i][j] for i in range(3)), F(0))
                     for j in range(DIM))
    upper = radius * sum(map(abs, combined), F(0)) - sum(
        (weight * limit for weight, limit in zip(weights, margins)), F(0))
    value = dot(objective, point)
    need(value == upper, "exact_primal_dual_equality")
    classification = "positive_reference_direction" if value > 0 else "no_positive_reference_direction_in_this_box_profile"
    return dict(classification=classification, optimal_value=record(value),
        primal_products=[record(v) for v in products], dual_upper=record(upper),
        quantized_endpoint_evaluated=False, actual_success_guaranteed=False)


def infeasibility(g0, g1, g2, cost, radius, margins, separator):
    _, normals = problem(g0, g1, g2, cost, radius, margins)
    weights = multipliers(separator)
    combined = tuple(sum((weights[i] * normals[i][j] for i in range(3)), F(0))
                     for j in range(DIM))
    required = sum((weight * limit for weight, limit in zip(weights, margins)), F(0))
    possible = radius * sum(map(abs, combined), F(0))
    need(required > possible, "strict_box_separation")
    return dict(classification="infeasible_reference_margin_profile",
        required=record(required), box_support=record(possible),
        gap=record(required - possible), actual_global_impossibility_claimed=False)


def zero_optimum(g0, g1, g2, cost, radius, dual):
    objective, normals = problem(g0, g1, g2, cost, radius, (F(0),) * 3)
    weights = multipliers(dual)
    need(all(objective[j] + sum((weights[i] * normals[i][j] for i in range(3)), F(0)) == 0
             for j in range(DIM)), "exact_polar_cone_certificate")
    return dict(classification="zero_homogeneous_reference_optimum",
        feasible_primal="zero", quantized_global_impossibility_claimed=False)
