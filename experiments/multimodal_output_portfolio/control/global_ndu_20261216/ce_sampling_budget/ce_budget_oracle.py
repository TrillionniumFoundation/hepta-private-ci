#!/usr/bin/env python3
"""Bounded sampling-error allocation oracle; no model execution or quality claim."""
import argparse
from decimal import Decimal as D, ROUND_FLOOR, localcontext
from fractions import Fraction as F
from itertools import product
import json
import math
from pathlib import Path

CASES = [
    {"name": "budget96", "a": ["1", "3", "5"], "c": [1, 2, 4], "m": [2, 3, 4], "d": [1, 2, 3], "B": 96},
    {"name": "budget26", "a": ["1", "3", "5"], "c": [1, 2, 4], "m": [2, 3, 4], "d": [1, 2, 3], "B": 26},
    {"name": "minimum_budget", "a": ["1", "3", "5"], "c": [1, 2, 4], "m": [2, 3, 4], "d": [1, 2, 3], "B": 24},
    {"name": "all_zero", "a": ["0", "0", "0"], "c": [1, 2, 4], "m": [2, 3, 4], "d": [1, 2, 3], "B": 96},
    {"name": "one_zero", "a": ["1", "0", "5"], "c": [1, 2, 4], "m": [2, 3, 4], "d": [1, 2, 3], "B": 96},
    {"name": "greedy2", "a": ["1", "4/3"], "c": [2, 3], "m": [1, 1], "d": [1, 1], "B": 8},
    {"name": "greedy3", "a": ["1", "4/3", "1/10"], "c": [2, 3, 1], "m": [1, 1, 1], "d": [1, 1, 1], "B": 9},
]


def rational(value):
    if type(value) not in (int, str, F):
        raise ValueError("use explicit integers or rational/decimal strings")
    return F(value)


def validate(case):
    a, c = tuple(map(rational, case["a"])), tuple(map(rational, case["c"]))
    m, degree, budget = tuple(case["m"]), tuple(case["d"]), rational(case["B"])
    if not 1 <= len(a) <= 8 or len({len(a), len(c), len(m), len(degree)}) != 1:
        raise ValueError("invalid dimensions")
    if any(x < 0 for x in a) or any(x <= 0 for x in c) or budget < 0:
        raise ValueError("invalid coefficient, cost, or budget")
    if any(type(x) is not int for x in (*m, *degree)) or any(not 1 <= y <= x for x, y in zip(m, degree)):
        raise ValueError("need integer M >= m >= degree >= 1")
    if sum(x * y for x, y in zip(c, m)) > budget:
        raise ValueError("infeasible minimum cost")
    return a, c, m, degree, budget


def dec(value):
    value = F(value)
    return D(value.numerator) / D(value.denominator)


def objective(a, counts):
    return sum((dec(x) / D(y).sqrt() for x, y in zip(a, counts)), D(0))


def integer_record(a, c, budget, counts):
    spent = sum(x * y for x, y in zip(c, counts))
    assert spent <= budget
    return {"counts": list(counts), "objective": str(objective(a, counts)),
            "spent": str(spent), "unused": str(budget - spent)}


def continuous(case, precision):
    a, costs, minimum, _, budget = validate(case)
    with localcontext() as ctx:
        ctx.prec = precision
        aa, cc, mm, bb = list(map(dec, a)), list(map(dec, costs)), list(map(D, minimum)), dec(budget)
        exact_minimum_cost = sum(x * y for x, y in zip(costs, minimum))
        base = dec(exact_minimum_cost)
        breakpoints = [x / (2 * c * m * m.sqrt()) for x, c, m in zip(aa, cc, mm)]
        iterations, tolerance = 0, D(10) ** (16 - precision)
        if not any(aa):
            low = high = D(0)
            counts = mm
            regime = "all_zero_minima_with_unused_budget"
        elif budget == exact_minimum_cost:
            low = high = max(breakpoints)
            counts = mm
            regime = "minimum_budget_all_lower_bounds"
        else:
            def allocation(lam):
                return [max(m, (x / (2 * lam * c)) ** (D(2) / 3)) if x else m
                        for x, c, m in zip(aa, cc, mm)]
            low, high = D(0), 2 * max(breakpoints)
            for iterations in range(1, 4 * precision + 1):
                mid = (low + high) / 2
                proposal = allocation(mid)
                spent = sum((c * n for c, n in zip(cc, proposal)), D(0))
                if spent > bb:
                    low = mid
                else:
                    high = mid
                if high - low <= tolerance * high:
                    break
            else:
                raise ArithmeticError("bisection did not converge")
            counts = allocation(high)
            regime = "positive_coefficients_binding_budget"
        spent = base if counts == mm else sum((c * n for c, n in zip(cc, counts)), D(0))
        marginal = [x / (2 * c * n * n.sqrt()) for x, c, n in zip(aa, cc, counts)]
        active = [n == m for n, m in zip(counts, mm)]
        free_error = max([abs(q - high) for q, at_min in zip(marginal, active) if not at_min] or [D(0)])
        active_error = max([max(D(0), q - high) for q, at_min in zip(marginal, active) if at_min] or [D(0)])
        complementarity = abs(high * (bb - spent))
        slack = bb - spent
        assert slack >= 0 and free_error <= tolerance * max(D(1), high)
        assert active_error <= tolerance * max(D(1), high)
        assert complementarity <= tolerance * max(D(1), bb)
        floor = tuple(max(m, int(n.to_integral_value(rounding=ROUND_FLOOR))) for m, n in zip(minimum, counts))
        floor_result = integer_record(a, costs, budget, floor)
        value, floor_value = objective(a, counts), D(floor_result["objective"])
        rounding_limit = D(2).sqrt() * value
        assert floor_value <= rounding_limit + tolerance * max(D(1), value)
        return {"precision": precision, "regime": regime, "counts": list(map(str, counts)),
                "objective": str(value), "spent": str(spent), "unused": str(slack),
                "lambda_low": str(low), "lambda_high": str(high), "iterations": iterations,
                "lower_active": active, "marginal_per_cost": list(map(str, marginal)),
                "free_kkt_residual": str(free_error), "active_kkt_violation": str(active_error),
                "complementarity_residual": str(complementarity), "numerical_tolerance": str(tolerance),
                "floor": floor_result, "floor_sqrt2_limit": str(rounding_limit),
                "floor_ratio": str(floor_value / value) if value else None}


def integer_domain(case):
    a, c, m, _, budget = validate(case)
    if any(x.denominator != 1 for x in (*c, budget)) or budget > 512:
        raise ValueError("integer oracle needs integer cost units and budget <= 512")
    c, budget = tuple(map(int, c)), int(budget)
    base = sum(x * y for x, y in zip(c, m))
    ranges = [range(lo, lo + (budget - base) // cost + 1) if coeff else range(lo, lo + 1)
              for coeff, cost, lo in zip(a, c, m)]
    return a, c, m, budget, ranges


def dynamic_program(case, precision):
    a, c, _, budget, ranges = integer_domain(case)
    with localcontext() as ctx:
        ctx.prec = precision
        states, transitions = {0: (D(0), ())}, 0
        for coeff, cost, choices in zip(a, c, ranges):
            terms = {n: dec(coeff) / D(n).sqrt() for n in choices}
            next_states = {}
            for used, (value, vector) in states.items():
                for n, term in terms.items():
                    total = used + cost * n
                    if total <= budget:
                        transitions += 1
                        candidate = (value + term, vector + (n,))
                        if total not in next_states or candidate < next_states[total]:
                            next_states[total] = candidate
            states = next_states
        value, spent, counts = min((v, used, xs) for used, (v, xs) in states.items())
        result = integer_record(a, c, budget, counts)
        assert D(result["objective"]) == value
        return {**result, "reachable_final_spends": len(states), "dp_transitions": transitions,
                "comparison_scope": "full finite state search with Decimal objective evaluation"}


def exhaustive(case, precision):
    a, c, _, budget, ranges = integer_domain(case)
    if math.prod(map(len, ranges)) > 1_000_000:
        raise ValueError("exhaustive oracle exceeds candidate cap")
    with localcontext() as ctx:
        ctx.prec = precision
        best, candidates, feasible = None, 0, 0
        for vector in product(*ranges):
            candidates += 1
            spent = sum(x * y for x, y in zip(c, vector))
            if spent > budget:
                continue
            feasible += 1
            candidate = (objective(a, vector), spent, vector)
            if best is None or candidate < best:
                best = candidate
        assert best is not None
        return {**integer_record(a, c, budget, best[2]), "cartesian_candidates": candidates,
                "feasible_vectors": feasible}


def marginal_greedy(case, precision):
    a, c, minimum, budget, _ = integer_domain(case)
    with localcontext() as ctx:
        ctx.prec = precision
        counts, remaining = list(minimum), budget - sum(x * y for x, y in zip(c, minimum))
        while True:
            offers = [(dec(x) * (1 / D(n).sqrt() - 1 / D(n + 1).sqrt()) / cost, -i, i)
                      for i, (x, cost, n) in enumerate(zip(a, c, counts)) if x and cost <= remaining]
            if not offers:
                break
            _, _, chosen = max(offers)
            counts[chosen] += 1
            remaining -= c[chosen]
        return integer_record(a, c, budget, counts)


def expect_rejection(fn, case, precision):
    try:
        fn(case, precision)
    except ValueError as exc:
        return str(exc)
    raise AssertionError("invalid input was accepted")


def verify():
    runs = []
    for case in CASES:
        versions = []
        for precision in (80, 120):
            relaxed, dp, brute = continuous(case, precision), dynamic_program(case, precision), exhaustive(case, precision)
            assert dp["counts"] == brute["counts"] and dp["objective"] == brute["objective"]
            with localcontext() as ctx:
                ctx.prec = precision
                tolerance = D(10) ** (20 - precision)
                assert D(relaxed["objective"]) <= D(dp["objective"]) + tolerance
                assert D(dp["objective"]) <= D(relaxed["floor"]["objective"]) + tolerance
            for i, coeff in enumerate(map(rational, case["a"])):
                if coeff == 0:
                    assert dp["counts"][i] == case["m"][i]
                    assert D(relaxed["counts"][i]) == case["m"][i]
            row = {"precision": precision, "continuous": relaxed, "integer_dp": dp, "independent_exhaustive": brute}
            if case["name"].startswith("greedy"):
                row["marginal_gain_per_cost_greedy"] = marginal_greedy(case, precision)
                assert D(row["marginal_gain_per_cost_greedy"]["objective"]) > D(dp["objective"])
            versions.append(row)
        assert versions[0]["integer_dp"]["counts"] == versions[1]["integer_dp"]["counts"]
        with localcontext() as ctx:
            ctx.prec = 130
            assert abs(D(versions[0]["integer_dp"]["objective"]) - D(versions[1]["integer_dp"]["objective"])) < D("1e-70")
        if not any(map(rational, case["a"])):
            assert versions[0]["integer_dp"]["counts"] == case["m"]
            assert F(versions[0]["integer_dp"]["unused"]) == 72
        runs.append({"input": case, "evaluations": versions})
    infeasible = {**CASES[0], "B": 23}
    rejections = {fn.__name__: expect_rejection(fn, infeasible, 80)
                  for fn in (continuous, dynamic_program, exhaustive)}
    fractional = {"name": "fractional_continuous", "a": ["1", "2"], "c": ["1/2", "3/2"],
                  "m": [1, 1], "d": [1, 1], "B": "5/2"}
    fractional_result = continuous(fractional, 120)
    rejections["fractional_integer_costs"] = expect_rejection(dynamic_program, fractional, 80)
    for name, change in [("negative_a", {"a": [-1, 3, 5]}), ("zero_cost", {"c": [1, 0, 4]}),
                         ("degree_exceeds_min", {"d": [3, 3, 4]}), ("float_min", {"m": [2.0, 3, 4]})]:
        rejections[name] = expect_rejection(continuous, {**CASES[0], **change}, 80)
    return {"schema": "hepta.ce-sampling-budget-oracle.v1", "complete": True,
            "engineering_only": True, "scientific_experiment_executed": False,
            "continuous_and_integer_coefficients": "predeclared rational values reparsed at each precision",
            "integer_exactness_scope": "all states of the zero-a-canonicalized finite problem searched; scores use 80/120 Decimal digits, not rigorous intervals",
            "zero_coefficient_convention": "fix zero-a dimensions at minima without changing the optimal objective; among objective ties choose less cost then lexicographic counts",
            "checks": {"dp_equals_independent_exhaustive": True, "cross_precision_integer_choice": True,
                       "continuous_le_dp_le_floor": True, "floor_le_sqrt2_continuous": True,
                       "kkt_residuals_within_recorded_tolerance": True, "greedy_counterexamples": True},
            "runs": runs, "rejections": rejections,
            "fractional_continuous_only": {"input": fractional, "result": fractional_result},
            "limits": ["Only the fixed separable sampling-error bound is minimized.",
                       "a, degrees, per-query failure probabilities, and query counts must be fixed before allocation.",
                       "Each c includes all fixed-degree U-statistic work, all charged queries, and full trajectory/forward cost.",
                       "Variable nested sample-tree products are outside the additive-cost model.",
                       "Critic, model, and control approximation errors are unchanged. No generation-quality or global-NDU claim."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("output must be new")
    result = verify()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": result["complete"], "cases": len(result["runs"]),
                      "precisions": [80, 120], "engineering_only": True}))

