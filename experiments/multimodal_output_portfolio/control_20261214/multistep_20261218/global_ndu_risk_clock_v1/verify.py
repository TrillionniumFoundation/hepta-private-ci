"""One bounded known-law comparison with independently expanded finite paths."""

import argparse
import datetime
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import platform
import resource
import time

from clock import FiniteClock, ce, ce_risk_derivative, example_graph
from enumerate_paths import best_direct, direct


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output, source_commit):
    root = Path(__file__).resolve().parent
    freeze = json.loads((root / "SOURCE_FREEZE.json").read_text())
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    before = {name: digest(root / name) for name in freeze["files"]}
    if before != freeze["files"] or len(source_commit) != 40:
        raise ValueError("source binding failed")
    output.mkdir(exist_ok=False)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    wall, cpu = time.perf_counter(), time.process_time()
    rows, failures = [], []
    cases_path = output / "CASES.jsonl"
    cases_path.touch(exist_ok=False)
    (output / "ATTEMPT.json").write_text(json.dumps({
        "source_commit": source_commit, "started_utc": started,
        "source_sha256": before, "partial_case_rows_written_immediately": True,
    }, indent=2) + "\n")

    def record(kind, passed, **details):
        item = {"kind": kind, "passed": bool(passed), **details}
        rows.append(item)
        with cases_path.open("a") as stream:
            stream.write(json.dumps(item, allow_nan=False) + "\n")
        if not passed:
            failures.append(item)

    max_error = 0.
    for discounts in protocol["discount_profiles"]:
        for eta in protocol["risk_parameters"]:
            values_by_budget = {}
            for budget in protocol["physical_budgets"]:
                graph = example_graph(tuple(discounts))
                controller = FiniteClock(graph)
                (best, best_policy, _), admissible = best_direct(graph, budget, eta)
                for exact, policy, paths in admissible:
                    computed = controller.value("root", budget, eta, policy)[0]
                    error = abs(computed - float(exact))
                    max_error = max(max_error, error)
                    record("fixed_policy_global_identity", error <= protocol["scalar_tolerance"],
                           discounts=discounts, eta=eta, budget=budget, policy=policy,
                           clock_value=computed, direct_decimal=str(exact), error=error,
                           path_rows=[{"p": str(p), "return": str(r), "spent": w}
                                      for p, r, w in paths],
                           physical_budget_respected=all(w <= budget for _, _, w in paths))
                value = controller.value("root", budget, eta)[0]
                values_by_budget[budget] = value
                error = abs(value - float(best))
                max_error = max(max_error, error)
                record("optimal_global_identity", error <= protocol["scalar_tolerance"],
                       discounts=discounts, eta=eta, budget=budget,
                       clock_value=value, direct_decimal=str(best), error=error,
                       directly_selected_policy=best_policy, feasible_policies=len(admissible))
                if discounts == [1., 1.]:
                    reset = controller.value("root", budget, eta, reset_risk=True)[0]
                    record("unit_discount_tower", abs(reset - value) <= protocol["scalar_tolerance"],
                           eta=eta, budget=budget, reset_value=reset, clock_value=value)
            record("nested_budget_monotonicity", values_by_budget[4] >= values_by_budget[3] - 2e-12,
                   discounts=discounts, eta=eta, values=values_by_budget)

    graph = example_graph()
    controller = FiniteClock(graph)
    record("pathwise_budget2_infeasible", not controller.feasible("root", 2))
    for budget, expected in ((3, 2), (4, 4)):
        _, possible = best_direct(graph, budget, 1.)
        record("feasible_policy_count", len(possible) == expected,
               budget=budget, observed=len(possible), expected=expected)
    record("risk_action_with_budget3_slow_rejected",
           tuple(a.name for a in controller.actions("slow", 1)) == ("safe",))
    zero = FiniteClock(example_graph((1., 0.)))
    record("zero_discount_still_checks_physical_budget", not zero.feasible("root", 2))
    values_zero = [zero.value("root", 4, 1., {"root": "observe", "fast": "safe", "slow": a})[0]
                   for a in ("safe", "risky")]
    record("zero_discount_removes_future_utility", values_zero[0] == values_zero[1], values=values_zero)
    expected_mean = direct(graph, {"root": "observe", "fast": "risky", "slow": "risky"}, 4, 0.)[0]
    record("eta0_expected_discounted_reward",
           controller.value("root", 4, 0., {"root": "observe", "fast": "risky", "slow": "risky"})[0]
           == float(expected_mean), expected=str(expected_mean))

    policy_clock = {"root": "observe",
                    "fast": controller.value("fast", 3, 1.)[1],
                    "slow": controller.value("slow", 2, .125)[1]}
    policy_reset = {"root": "observe",
                    "fast": controller.value("fast", 3, 1., reset_risk=True)[1],
                    "slow": controller.value("slow", 2, 1., reset_risk=True)[1]}
    correct_global = direct(graph, policy_clock, 4, 1.)[0]
    reset_global = direct(graph, policy_reset, 4, 1.)[0]
    with localcontext() as ctx:
        ctx.prec = 70
        gap = correct_global - reset_global
    counterexample = {"clock_policy": policy_clock, "reset_policy": policy_reset,
                      "clock_global_ce": str(correct_global), "reset_policy_global_ce": str(reset_global),
                      "global_ce_gap": str(gap),
                      "reset_recursion_value": controller.value("root", 4, 1., reset_risk=True)[0]}
    record("discount_changes_optimal_action", policy_clock != policy_reset, **counterexample)
    record("reset_policy_loses_global_objective", correct_global > reset_global, **counterexample)

    spec = protocol["discount_tangent"]
    x, p, eta, d = spec["payoffs"], spec["probabilities"], spec["initial_eta"], spec["discount"]
    child = ce(x, p, eta * d)
    correct_tangent = child + d * eta * ce_risk_derivative(x, p, eta * d)
    with localcontext() as ctx:
        ctx.prec = 70
        xd = [Decimal(str(v)) for v in x]
        ed, dd = Decimal(str(eta)), Decimal(str(d))
        terms = [Decimal(str(w)) * (-ed * dd * v).exp() for w, v in zip(p, xd, strict=True)]
        exact_tangent = sum(w * v for w, v in zip(terms, xd, strict=True)) / sum(terms)

        def direct_scaled(scale):
            return -sum(Decimal(str(w)) * (-ed * scale * v).exp()
                        for w, v in zip(p, xd, strict=True)).ln() / ed

        differences = []
        for step in spec["finite_difference_steps"]:
            h = Decimal(str(step))
            slope = (direct_scaled(dd + h) - direct_scaled(dd - h)) / (2 * h)
            differences.append({"step": step, "decimal_slope": str(slope),
                                "error": float(abs(slope - exact_tangent))})
    tangent = {"correct_recursive_tangent": correct_tangent,
               "direct_decimal_tangent": str(exact_tangent),
               "omitted_clock_tangent": child,
               "omission_error": abs(child - float(exact_tangent)),
               "central_differences": differences}
    record("risk_clock_discount_tangent", abs(correct_tangent - float(exact_tangent)) <= 2e-12, **tangent)
    record("independent_discount_difference", differences[-1]["error"] < spec["final_tolerance"], **tangent)
    record("omitting_risk_clock_is_detected", tangent["omission_error"] > 1e-3, **tangent)

    after = {name: digest(root / name) for name in freeze["files"]}
    record("frozen_sources_unchanged", before == after)
    result = {"schema": "hepta.global-ndu-risk-clock.executed-reference.v1",
              "source_commit": source_commit, "source_sha256": before,
              "started_utc": started,
              "completed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "python": platform.python_version(), "comparisons": len(rows),
              "passed": not failures, "failures": failures, "max_scalar_error": max_error,
              "counterexample": counterexample, "discount_tangent": tangent,
              "scope": protocol["scope"], "new_model_calls": 0}
    result["cases_sha256"] = digest(cases_path)
    (output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))
    return 0 if not failures else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.source_commit))
