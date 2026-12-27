"""Exact independent-oracle checks of value/error bounds, including thresholds."""
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import time

from allocator import Problem, solve, value
from bounds import assess, error_bounds, robust_assess
from qualify import face_oracle, encoded


HERE = Path(__file__).resolve().parent


def main():
    began = time.perf_counter()
    rng = random.Random(9325471302)
    fixtures = [
        (Problem((F(1),), (F(1),), (F(1),), (F(2),), F(2)), (F(1, 4),)),
        (Problem((F(1),), (F(1),), (F(1),), (F(2),), F(2)), (F(-1, 4),)),
        (Problem((F(0),), (F(1),), (F(1),), (F(1),), F(1)), (F(1, 8),)),
        (Problem((F(1),), (F(1),), (F(1),), (F(1),), F(1)), (F(-1, 8),)),
        (Problem((F(2), F(1)), (F(1), F(2)), (F(2), F(1)), (F(1), F(1)), F(1)), (F(-1, 8), F(1, 8))),
        (Problem((F(3), F(-1)), (F(1), F(1)), (F(1), F(2)), (F(1), F(1)), F(0)), (F(1), F(1))),
        (Problem((F(3),), (F(1),), (F(1),), (F(0),), F(2)), (F(1),)),
        (Problem((F(-2),), (F(1),), (F(1),), (F(1),), F(1)), (F(-1, 2),)),
    ]
    for _ in range(24):
        n = rng.randint(1, 4)
        fixtures.append((Problem(
            tuple(F(rng.randint(-4, 12), 5) for _ in range(n)),
            tuple(F(rng.randint(1, 8), 4) for _ in range(n)),
            tuple(F(rng.randint(1, 7), 3) for _ in range(n)),
            tuple(F(rng.randint(0, 6), 3) for _ in range(n)),
            F(rng.randint(0, 12), 4)),
            tuple(F(rng.randint(-3, 3), 16) for _ in range(n))))
    faces = dual_checks = robust_checks = sensitivity_checks = 0
    categories = {"both_active": 0, "both_idle": 0, "missed_activation": 0, "unnecessary_activation": 0}
    robust_categories = {"active": 0, "idle": 0, "undetermined": 0}
    cases = []
    for index, (p, delta) in enumerate(fixtures):
        estimated = replace(p, marginal=tuple(a + e for a, e in zip(p.marginal, delta)))
        true_oracle, count, _ = face_oracle(p); faces += count
        estimated_oracle, count, _ = face_oracle(estimated); faces += count
        solved = solve(estimated)
        assert (solved["continuous_gross_value"], solved["continuous_rates"]) == estimated_oracle
        errors = tuple(abs(e) for e in delta)
        bounds = error_bounds(estimated, errors)
        E = bounds["uniform_gross_value_error_upper"]
        quadratic = bounds["exact_estimated_optimizer_continuous_regret_upper"]
        rate_error = sum((d * (s - r) ** 2 for d, s, r in zip(p.curvature, estimated_oracle[1], true_oracle[1])), F(0))
        continuous_regret = true_oracle[0] - value(p, estimated_oracle[1])
        assert rate_error <= bounds["optimal_rates_D_distance_squared_upper"]
        assert F(0) <= continuous_regret <= quadratic
        assert abs(true_oracle[0] - estimated_oracle[0]) <= E
        sensitivity_checks += 3
        fees = sorted({F(0), true_oracle[0], estimated_oracle[0],
                       (true_oracle[0] + estimated_oracle[0]) / 2,
                       max(true_oracle[0], estimated_oracle[0]) + F(1, 32)})
        fee_records = []
        for fee in fees:
            true_problem = replace(p, activation_fee=fee)
            estimate_problem = replace(estimated, activation_fee=fee)
            true_active, estimated_active = true_oracle[0] > fee, estimated_oracle[0] > fee
            true_net = max(F(0), true_oracle[0] - fee)
            executed_net = value(p, estimated_oracle[1]) - fee if estimated_active else F(0)
            regret = true_net - executed_net
            assert regret >= 0
            if true_active and estimated_active:
                category = "both_active"; assert regret <= quadratic
            elif not true_active and not estimated_active:
                category = "both_idle"; assert regret == 0
            elif true_active:
                category = "missed_activation"; assert regret <= E
            else:
                category = "unnecessary_activation"; assert regret <= E
            categories[category] += 1
            for rates in (tuple(F(0) for _ in p.marginal),
                          tuple(r / 2 for r in estimated_oracle[1]), estimated_oracle[1]):
                for price in (F(0), solved["resource_shadow_price"], solved["resource_shadow_price"] + F(1, 3)):
                    result = assess(estimate_problem, rates, price)
                    assert result["continuous_value_lower"] <= estimated_oracle[0] <= result["continuous_value_upper"]
                    assert result["best_of_supplied_plan_and_idle_net_value"] <= max(F(0), estimated_oracle[0] - fee) <= result["optimal_net_value_upper"]
                    dual_checks += 1
                    robust = robust_assess(estimate_problem, rates, price, errors)
                    assert robust["true_continuous_value_lower"] <= true_oracle[0] <= robust["true_continuous_value_upper"]
                    chosen_value = value(true_problem, robust["selected_rates"]) - fee if robust["selected_activate"] else F(0)
                    assert chosen_value >= robust["selected_true_net_value_lower"] >= 0
                    assert F(0) <= true_net - chosen_value <= robust["selected_true_regret_upper"]
                    classification = robust["true_optimal_activation"]
                    if classification == "active": assert true_active
                    if classification == "idle": assert not true_active
                    robust_categories[classification] += 1
                    robust_checks += 1
            perfect = assess(estimate_problem, estimated_oracle[1], solved["resource_shadow_price"])
            assert perfect["net_value_gap"] == perfect["continuous_value_gap"] == 0
            fee_records.append({"fee": fee, "category": category, "actual_regret": regret})
        cases.append({"index": index, "true_problem": p.__dict__, "delta": delta,
                      "true_oracle": true_oracle, "estimated_oracle": estimated_oracle,
                      "bounds": bounds, "rate_error_squared": rate_error,
                      "continuous_regret": continuous_regret, "fees": fee_records})
    p = Problem((F(1), F(1)), (F(1), F(1)), (F(1), F(1)), (F(1), F(1)), F(1))
    invalid = [
        lambda: assess(p, (F(1), F(1)), F(0)),
        lambda: assess(p, (F(-1), F(0)), F(0)),
        lambda: assess(p, (F(0), F(0)), F(-1)),
        lambda: assess(p, (0.0, F(0)), F(0)),
        lambda: assess(p, (F(0),), F(0)),
        lambda: error_bounds(p, (F(-1), F(0))),
        lambda: error_bounds(p, (0.1, F(0))),
    ]
    rejected = 0
    for call in invalid:
        try: call()
        except (ValueError, TypeError): rejected += 1
        else: raise AssertionError("Invalid primal/dual/error input accepted")
    assert all(categories.values()) and all(robust_categories.values())
    result = {"schema": "ndu.exact-local-value-bounds-qualification.v1", "passed": True,
              "fixtures": len(fixtures), "independent_faces_examined": faces,
              "sensitivity_checks": sensitivity_checks, "primal_dual_checks": dual_checks,
              "robust_plan_checks": robust_checks, "activation_cases": categories,
              "robust_classifications": robust_categories, "invalid_inputs_rejected": rejected,
              "arithmetic": "exact Fraction; no tolerance", "seed": 9325471302,
              "wall_seconds": time.perf_counter() - began,
              "new_model_native_codec_target_calls": 0,
              "actual_critic_error_calibrated": False,
              "whole_NDU_or_generation_error_bound_claim": False,
              "N7_or_existing_candidates_changed": False,
              "source_sha256": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest()
                                  for n in ("bounds.py", "qualify_bounds.py", "allocator.py", "qualify.py")},
              "cases": cases}
    output = HERE / "BOUNDS_RESULT.json"
    with output.open("x") as handle:
        handle.write(json.dumps(encoded(result), ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps(encoded({k: v for k, v in result.items() if k != "cases"})))


if __name__ == "__main__":
    main()
