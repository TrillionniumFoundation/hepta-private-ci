"""Exact whole-budget frontier of a finite expected-compute NDU portfolio."""

from fractions import Fraction
import math


def rational(value):
    if type(value) is bool:
        raise ValueError("Boolean is not a portfolio coefficient")
    if isinstance(value, Fraction):
        return value
    if type(value) is int:
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction.from_float(value)
    raise ValueError("Expected an exact Fraction, integer or finite F64 coefficient")


def packed(value):
    value = rational(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def unpacked(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def build_frontier(names, moments, costs):
    if (not 1 <= len(names) <= 128 or any(not isinstance(n, str) or not n for n in names)
            or len(set(names)) != len(names) or len(moments) != len(names) or len(costs) != len(names)):
        raise ValueError("Expected1..128 named candidates with aligned coefficients")
    moments, costs = list(map(rational, moments)), list(map(rational, costs))
    if min(moments) <= 0 or min(costs) < 0:
        raise ValueError("Positive exponential moments and nonnegative expected costs required")
    points = sorted(zip(costs, moments, names))
    pareto, best_moment = [], None
    seen_cost = None
    for cost, moment, name in points:
        if cost == seen_cost:
            continue
        seen_cost = cost
        if best_moment is None or moment < best_moment:
            pareto.append((cost, moment, name))
            best_moment = moment
    hull = []
    for point in pareto:
        while len(hull) >= 2:
            a, b = hull[-2:]
            if ((b[1] - a[1]) * (point[0] - b[0])
                    < (point[1] - b[1]) * (b[0] - a[0])):
                break
            hull.pop()
        hull.append(point)
    segments = []
    for left, right in zip(hull, hull[1:]):
        multiplier = (left[1] - right[1]) / (right[0] - left[0])
        intercept = left[1] + multiplier * left[0]
        reduced = {name: moment + multiplier * cost - intercept for cost, moment, name in points}
        if multiplier <= 0 or min(reduced.values()) < 0:
            raise AssertionError("Hull segment lacks a global supporting dual line")
        segments.append({"left_name": left[2], "right_name": right[2],
                         "left_budget": packed(left[0]), "right_budget": packed(right[0]),
                         "dual_multiplier": packed(multiplier), "dual_intercept": packed(intercept),
                         "all_candidate_reduced_costs": {key: packed(value) for key, value in reduced.items()}})
    return {"schema": "hepta.ndu.parametric-portfolio-frontier.v1",
            "candidates": [{"name": name, "cost": packed(cost), "moment": packed(moment)}
                           for cost, moment, name in points],
            "knots": [{"name": name, "cost": packed(cost), "moment": packed(moment)}
                      for cost, moment, name in hull], "segments": segments,
            "below_minimum_budget": "infeasible", "above_final_knot": "constant minimum moment",
            "scope": "All rational budgets for these supplied finite coefficients; expected cost, not pathwise cost"}


def evaluate(frontier, budget):
    budget = rational(budget)
    knots = frontier["knots"]
    if budget < unpacked(knots[0]["cost"]):
        return {"status": "infeasible", "budget": packed(budget), "weights": []}
    if budget >= unpacked(knots[-1]["cost"]):
        final = knots[-1]
        return {"status": "optimal", "budget": packed(budget), "moment": final["moment"],
                "expected_cost": final["cost"], "dual_multiplier": packed(0),
                "weights": [{"name": final["name"], "weight": packed(1)}]}
    for left, right, segment in zip(knots, knots[1:], frontier["segments"]):
        lower, upper = unpacked(left["cost"]), unpacked(right["cost"])
        if lower <= budget < upper:
            high_weight = (budget - lower) / (upper - lower)
            value = (1 - high_weight) * unpacked(left["moment"]) + high_weight * unpacked(right["moment"])
            multiplier, intercept = unpacked(segment["dual_multiplier"]), unpacked(segment["dual_intercept"])
            if value != intercept - multiplier * budget:
                raise AssertionError("Parametric primal and dual values differ")
            weights = [(left["name"], 1 - high_weight), (right["name"], high_weight)]
            return {"status": "optimal", "budget": packed(budget), "moment": packed(value),
                    "expected_cost": packed(budget), "dual_multiplier": packed(multiplier),
                    "weights": [{"name": name, "weight": packed(weight)} for name, weight in weights if weight]}
    raise AssertionError("A feasible budget was omitted by the complete frontier")
