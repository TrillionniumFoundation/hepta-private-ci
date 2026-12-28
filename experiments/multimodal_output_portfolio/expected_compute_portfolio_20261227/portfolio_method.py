"""Exact finite-coefficient expected-compute portfolio and whole-policy selection.

Exactness concerns rational interpretations of supplied finite coefficients.
It does not turn F64 model computations or a finite dataset into population truth.
"""

from fractions import Fraction
import math
import time


def rational(value):
    if isinstance(value, bool):
        raise ValueError("Boolean is not a portfolio coefficient")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Portfolio coefficients must be finite")
        return Fraction.from_float(value)
    if isinstance(value, str):
        return Fraction(value)
    raise TypeError("Use an int, finite binary64 float, fraction or rational string")


def packed(value):
    value = rational(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator), "float": float(value)}


def unpacked(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def exact_stored_mean(values):
    """Exact arithmetic over stored scalar values; no extra rounded mean step."""
    items = [rational(float(value)) for value in values]
    if not items:
        raise ValueError("A nonempty fixed input population is required")
    return sum(items, Fraction(0)) / len(items)


def solve_portfolio(names, moments, expected_compute, budget, eta=2.0):
    """Enumerate finite-polytope vertices and verify exact primal/dual residuals."""
    if (not names or len(set(names)) != len(names) or any(not isinstance(name, str) or not name for name in names)
            or len(moments) != len(names) or len(expected_compute) != len(names)):
        raise ValueError("Expected distinct candidate names with aligned coefficient arrays")
    if not math.isfinite(eta) or eta <= 0:
        raise ValueError("Positive finite eta is required")
    moments, costs, budget = tuple(map(rational, moments)), tuple(map(rational, expected_compute)), rational(budget)
    if min(moments) <= 0 or min(costs) < 0:
        raise ValueError("Moments must be positive and expected compute nonnegative")
    minimum_cost = min(costs)
    if budget < minimum_cost:
        return {"status": "infeasible", "budget": packed(budget), "minimum_candidate_compute": packed(minimum_cost),
                "support_size": 0, "weights": [], "reason": "Budget is below every candidate's fixed-population expected compute"}
    vertices = [(moments[k], costs[k], ((k, Fraction(1)),)) for k in range(len(names)) if costs[k] <= budget]
    for first in range(len(names)):
        for second in range(first + 1, len(names)):
            low, high = sorted((first, second), key=lambda k: (costs[k], names[k]))
            if not costs[low] < budget < costs[high]:
                continue
            high_weight = (budget - costs[low]) / (costs[high] - costs[low])
            weights = ((low, 1 - high_weight), (high, high_weight))
            value = sum((moments[k] * weight for k, weight in weights), Fraction(0))
            vertices.append((value, budget, weights))
    value, compute, support = min(vertices, key=lambda item: (
        item[0], item[1], len(item[2]), tuple(sorted(names[k] for k, _ in item[2]))))
    support = tuple(sorted(support, key=lambda item: names[item[0]]))

    if len(support) == 2:
        first, second = support[0][0], support[1][0]
        multiplier = (moments[first] - moments[second]) / (costs[second] - costs[first])
        lower_multiplier, upper_multiplier = multiplier, multiplier
    elif compute < budget:
        multiplier = lower_multiplier = upper_multiplier = Fraction(0)
    else:
        selected = support[0][0]
        lower_multiplier, upper_multiplier = Fraction(0), None
        for k in range(len(names)):
            difference = costs[k] - costs[selected]
            if difference > 0:
                lower_multiplier = max(lower_multiplier, (moments[selected] - moments[k]) / difference)
            elif difference < 0:
                bound = (moments[selected] - moments[k]) / difference
                upper_multiplier = bound if upper_multiplier is None else min(upper_multiplier, bound)
            elif moments[k] < moments[selected]:
                raise AssertionError("Selected a dominated equal-cost candidate")
        if upper_multiplier is not None and lower_multiplier > upper_multiplier:
            raise AssertionError("No nonnegative dual multiplier supports the selected primal point")
        multiplier = lower_multiplier
    intercept = min(moments[k] + multiplier * costs[k] for k in range(len(names)))
    dual_value = intercept - multiplier * budget
    reduced = {names[k]: moments[k] + multiplier * costs[k] - intercept for k in range(len(names))}
    exact_weight_sum = sum((weight for _, weight in support), Fraction(0))
    exact_compute = sum((costs[k] * weight for k, weight in support), Fraction(0))
    exact_value = sum((moments[k] * weight for k, weight in support), Fraction(0))
    if (multiplier < 0 or exact_weight_sum != 1 or exact_compute != compute or compute > budget
            or exact_value != value or value != dual_value or multiplier * (compute - budget) != 0
            or any(reduced[names[k]] != 0 for k, _ in support)):
        raise AssertionError("Exact finite-coefficient primal/dual optimality residual failed")
    at_left_boundary = budget == minimum_cost
    return {"status": "optimal", "budget": packed(budget), "minimum_candidate_compute": packed(minimum_cost),
            "objective_moment": packed(value), "expected_compute": packed(compute),
            "root_ce": -math.log(float(value)) / eta, "eta": eta, "support_size": len(support),
            "weights": [{"name": names[k], "weight": packed(weight)} for k, weight in support],
            "budget_slack": packed(budget - compute), "budget_is_active": bool(compute == budget),
            "dual_multiplier": packed(multiplier), "dual_value": packed(dual_value),
            "dual_optimal_interval": {"lower": packed(lower_multiplier),
                                      "upper": None if upper_multiplier is None else packed(upper_multiplier)},
            "CE_budget_right_derivative": float(lower_multiplier) / (eta * float(value)),
            "CE_budget_left_derivative": None if at_left_boundary or upper_multiplier is None
                                          else float(upper_multiplier) / (eta * float(value)),
            "left_derivative_domain_note": "Outside feasible budget domain" if at_left_boundary else "Within feasible domain",
            "optimality_proof": {"coefficient_domain": "Exact rationals supplied to this finite candidate LP",
                                 "primal_dual_gap": packed(value - dual_value),
                                 "complementarity_residual": packed(multiplier * (compute - budget)),
                                 "reduced_costs": {key: packed(number) for key, number in reduced.items()},
                                 "enumerated_vertices": len(vertices)},
            "scope": "Fixed candidate class and fixed input-population coefficients only; expected selected-policy dense MAC excludes selector/dispatch overhead"}


def select_whole_policy(solution, rng):
    """Draw one complete resident policy before any encoder/refiner is executed.

    The caller's getrandbits(k) must return an unbiased k-bit integer under its
    declared randomness model. Reproducible PRNG runs are finite execution audits.
    """
    started = time.perf_counter()
    if solution["status"] != "optimal" or not 1 <= len(solution["weights"]) <= 2:
        raise ValueError("A feasible one/two-policy portfolio is required")
    weights = [(item["name"], unpacked(item["weight"])) for item in solution["weights"]]
    if any(weight <= 0 for _, weight in weights) or sum((weight for _, weight in weights), Fraction(0)) != 1:
        raise ValueError("Invalid exact portfolio lottery")
    attempts, random_bits, uniform_integer = 0, 0, None
    if len(weights) == 1:
        selected = weights[0][0]
    else:
        numerator, denominator = weights[0][1].numerator, weights[0][1].denominator
        bits = (denominator - 1).bit_length()
        while True:
            uniform_integer = rng.getrandbits(bits)
            attempts += 1
            random_bits += bits
            if not isinstance(uniform_integer, int) or not 0 <= uniform_integer < 2 ** bits:
                raise ValueError("RNG did not return a valid k-bit integer")
            if uniform_integer < denominator:
                break
        selected = weights[0 if uniform_integer < numerator else 1][0]
    return selected, {"selected_policy": selected, "whole_policy_selected_before_generation": True,
                      "selector_random_bit_requests": random_bits, "selector_integer_draw_attempts": attempts,
                      "selector_integer_rejections": max(0, attempts - 1), "accepted_uniform_integer": uniform_integer,
                      "selector_dense_linear_macs": 0, "selector_wall_seconds": time.perf_counter() - started,
                      "cost_scope": "Zero dense MAC does not mean zero compute; integer/RNG/control and wall work reported separately. Models must already be resident."}


def execute_whole_policy(solution, observed_input, selection_rng, dispatch):
    """Dispatch exactly one existing contingent policy; do not mix output pixels."""
    selected, receipt = select_whole_policy(solution, selection_rng)
    started = time.perf_counter()
    output = dispatch(selected, observed_input)
    receipt["selected_policy_dispatch_wall_seconds"] = time.perf_counter() - started
    receipt["candidate_forward_calls"] = 1
    return {"output": output, "selection": receipt}
