"""Independent dual sweep, degenerate boundaries and whole-policy lottery checks."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

from portfolio_method import execute_whole_policy, solve_portfolio, unpacked


def independent_dual_value(moments, costs, budget):
    """One-dimensional dual breakpoints, independent of primal vertices."""
    if budget < min(costs):
        return None
    breakpoints = {Fraction(0)}
    for first in range(len(costs)):
        for second in range(first):
            if costs[first] != costs[second]:
                crossing = (moments[first] - moments[second]) / (costs[second] - costs[first])
                if crossing >= 0:
                    breakpoints.add(crossing)
    return max(min(moment + multiplier * cost for moment, cost in zip(moments, costs))
               - multiplier * budget for multiplier in breakpoints)


def qualify():
    cases = []
    names, moments, costs = ["a", "b", "c"], list(map(Fraction, ("1", "0.5", "0.4"))), list(map(Fraction, (0, 1, 2)))
    knot = solve_portfolio(names, moments, costs, 1)
    if (knot["support_size"] != 1 or unpacked(knot["dual_optimal_interval"]["lower"]) != Fraction(1, 10)
            or unpacked(knot["dual_optimal_interval"]["upper"]) != Fraction(1, 2)
            or abs(knot["CE_budget_left_derivative"] - 0.5) > 1e-14
            or abs(knot["CE_budget_right_derivative"] - 0.1) > 1e-14):
        raise AssertionError("Pure-vertex dual interval or one-sided CE derivatives differ")
    cases.append({"case": "kink_shadow_price_interval", "passed": True, "solution": knot})
    left = solve_portfolio(names, moments, costs, 0)
    if left["CE_budget_left_derivative"] is not None or left["dual_optimal_interval"]["upper"] is not None:
        raise AssertionError("The left infeasible domain was assigned a finite marginal derivative")
    cases.append({"case": "minimum_compute_boundary", "passed": True, "solution": left})
    pair = solve_portfolio(names, moments, costs, Fraction(3, 2))
    if pair["support_size"] != 2 or unpacked(pair["objective_moment"]) != Fraction(9, 20):
        raise AssertionError("Non-dominated interior pair did not improve the budget-feasible pure candidate")
    cases.append({"case": "non_dominated_interior_mixture", "passed": True, "solution": pair})
    flat = solve_portfolio(names, moments, costs, 4)
    if not (flat["support_size"] == 1 and unpacked(flat["dual_multiplier"]) == 0 and unpacked(flat["budget_slack"]) == 2):
        raise AssertionError("A nonbinding budget did not retain the best pure candidate")
    cases.append({"case": "nonbinding_budget", "passed": True, "solution": flat})
    equal = solve_portfolio(["duplicate_b", "dominated", "duplicate_a"], [Fraction(1, 2), Fraction(3, 4), Fraction(1, 2)], [3, 3, 3], 3)
    if equal["support_size"] != 1 or equal["weights"][0]["name"] != "duplicate_a" or unpacked(equal["dual_multiplier"]) != 0:
        raise AssertionError("Equal-cost/different-moment/duplicate degeneracy was not handled deterministically")
    cases.append({"case": "equal_cost_duplicate_and_dominated", "passed": True, "solution": equal})
    collinear = solve_portfolio(["a", "b", "c"], [1, Fraction(3, 4), Fraction(1, 2)], [0, 1, 2], Fraction(3, 2))
    if collinear["support_size"] > 2 or unpacked(collinear["objective_moment"]) != Fraction(5, 8):
        raise AssertionError("A collinear optimal face did not admit the expected sparse optimum")
    cases.append({"case": "collinear_optimal_face", "passed": True, "solution": collinear})
    infeasible_only = [solve_portfolio(["x", "y"], [Fraction(1, 2), Fraction(1, 3)], [4, 7], b)
                       for b in (-1, 0, 1, 2, 3)]
    if any(result["status"] != "infeasible" or result["weights"] for result in infeasible_only):
        raise AssertionError("An all-infeasible budget set was filled with a fabricated policy")
    cases.append({"case": "all_budgets_infeasible", "passed": True, "results": infeasible_only})
    for eta in (0.0, -1.0, float("nan"), float("inf")):
        try:
            solve_portfolio(names, moments, costs, 1, eta)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid eta was accepted")
    for budget in (float("nan"), float("inf"), -float("inf")):
        try:
            solve_portfolio(names, moments, costs, budget)
        except ValueError:
            pass
        else:
            raise AssertionError("Nonfinite budget was accepted")
    cases.append({"case": "eta_and_budget_domain", "passed": True})

    rng, checked, infeasible, pair_solutions = random.Random(2026122708), 0, 0, 0
    for count in range(3, 9):
        for fixture in range(12):
            ms = [Fraction(rng.randint(1, 40), 50) for _ in range(count)]
            cs = [Fraction(rng.randint(0, 14)) for _ in range(count)]
            for budget in range(-1, 17):
                result = solve_portfolio(["candidate_" + str(k) for k in range(count)], ms, cs, budget)
                independent = independent_dual_value(ms, cs, Fraction(budget))
                checked += 1
                if independent is None:
                    if result["status"] != "infeasible":
                        raise AssertionError("An infeasible budget was declared feasible")
                    infeasible += 1
                elif (result["status"] != "optimal" or unpacked(result["objective_moment"]) != independent
                      or unpacked(result["optimality_proof"]["primal_dual_gap"]) != 0 or result["support_size"] > 2):
                    raise AssertionError("Primal enumeration differs from the independent dual sweep")
                else:
                    pair_solutions += int(result["support_size"] == 2)
    cases.append({"case": "independent_dual_breakpoint_sweep", "fixture_seed": 2026122708, "LP_cases": checked,
                  "infeasible_cases": infeasible, "two_policy_optima": pair_solutions, "passed": True})

    lottery = solve_portfolio(["cheap", "costly"], [1, Fraction(2, 5)], [0, 3], 1)
    payloads = {"cheap": {"pixels": [0.0, 1.0], "route": "COMPLETE_A"},
                "costly": {"pixels": [1.0, 0.0], "route": "COMPLETE_B"}}
    choices, observed = [], {"observed_input_only": True}

    class FixedBits:
        def __init__(self, values):
            self.values = iter(values)

        def getrandbits(self, bits):
            return next(self.values)

    for integer in range(3):
        called = []

        def dispatch(name, inputs):
            if inputs is not observed:
                raise AssertionError("Input identity changed at dispatch")
            called.append(name)
            return payloads[name]

        result = execute_whole_policy(lottery, observed, FixedBits([integer]), dispatch)
        selected = result["selection"]["selected_policy"]
        if len(called) != 1 or called[0] != selected or result["output"] is not payloads[selected]:
            raise AssertionError("The lottery mixed outputs or called more than one policy")
        choices.append(selected)
    if choices.count("cheap") != 2 or choices.count("costly") != 1:
        raise AssertionError("Uniform integers did not implement the nonuniform rational weights")
    rejected = execute_whole_policy(lottery, observed, FixedBits([3, 2]), lambda name, value: payloads[name])
    if (rejected["selection"]["selector_integer_rejections"] != 1
            or rejected["selection"]["selector_random_bit_requests"] != 4
            or rejected["selection"]["selected_policy"] != "costly"):
        raise AssertionError("Rejection sampling changed the complete-policy lottery")
    cases.append({"case": "exact_nonuniform_integer_lottery_and_whole_output_dispatch", "uniform_domain": [0, 1, 2],
                  "selected_policies": choices, "recorded_rejections": 1, "passed": True})
    cases.append({"case": "expected_budget_is_not_path_budget", "budget": 1,
                  "selected_deterministic_component_costs": [0, 0, 3], "mean_cost": 1,
                  "paths_exceeding_budget": 1, "passed": True})
    with tempfile.TemporaryDirectory(prefix="ndu_portfolio_missing_input_") as temporary:
        location = Path(temporary)
        command = [sys.executable, str(Path(__file__).with_name("run_training_portfolio.py")),
                   "--collections", str(location / "missing_collections"), "--train", str(location / "missing_train.npz"),
                   "--numpy-model", str(location / "missing_numpy_model.py"), "--output", str(location / "failure")]
        process = subprocess.run(command, capture_output=True, text=True, timeout=30)
        failure = json.loads((location / "failure/FAILED_RUN.json").read_text())
        if (process.returncode == 0 or failure["error_type"] != "FileNotFoundError"
                or failure["phase"] != "load_original_training_and_frozen_laws" or failure["new_evaluation_data_read"]
                or failure["audit_progress"]["audit_rows"] != 0):
            raise AssertionError("Missing-input runner did not fail before scientific execution with a retained receipt")
    cases.append({"case": "runner_missing_input_receipt_before_science", "passed": True})
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).parent
    sources = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
               for name in ("portfolio_method.py", "run_training_portfolio.py", "qualify_portfolio.py", "PROTOCOL.json")}
    cases = qualify()
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump({"schema": "hepta.expected-compute-portfolio.synthetic-qualification.v1", "all_passed": True,
                   "source_sha256": sources, "cases": cases,
                   "scope": "Synthetic rational and dispatch controls only; no candidate law coefficients or original/evaluation inputs read."},
                  handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"case_groups": len(cases), "all_passed": True, "output": str(args.output)}))
