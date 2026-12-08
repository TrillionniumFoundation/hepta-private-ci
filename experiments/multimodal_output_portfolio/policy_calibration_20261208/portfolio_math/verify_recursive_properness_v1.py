"""Independent finite checks of recursive properness conditions and failures.

Only Fraction and the Python standard library are used. The examples specify
which variables are revealed at each time. No Torch, project solver, sampled
data, neural model, automatic differentiation, or optimizer is involved.
"""

from __future__ import annotations

import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


def g(value: F, instant: F = F(1), beta: F = F(1)) -> F:
    if value <= 0 or instant < 0 or beta <= 0:
        raise ValueError("This finite reference has a strictly positive domain")
    return value / (beta + instant * value)


def brier_risk(p: F, q: F) -> F:
    return q * (p - 1) ** 2 + (1 - q) * p**2


def fixed_information_sufficient_examples() -> dict:
    qs = (F(1, 4), F(1, 2), F(3, 4))
    reports = tuple(F(index, 4) for index in range(5))
    examples = []
    for q in qs:
        values = []
        for p in reports:
            # The two exogenous states are independent of the unrevealed target.
            risk = 1 + brier_risk(p, q)
            child = F(1, 3) * g(risk, F(1), F(1)) + F(2, 3) * g(
                risk, F(1, 2), F(3, 4)
            )
            values.append((p, g(child, F(1, 4), F(3, 4))))
        minimum = min(value for _, value in values)
        assert [p for p, value in values if value == minimum] == [q]
        examples.append({"q": str(q), "minimum_W": str(minimum)})

    qs_by_state = (F(1, 4), F(3, 4))
    weights = (F(1, 3), F(2, 3))
    all_values = []
    for policy in product(reports, repeat=2):
        child = sum(
            weights[index]
            * g(
                1 + brier_risk(policy[index], qs_by_state[index]),
                F(index + 1, 2),
                F(3, 4),
            )
            for index in range(2)
        )
        all_values.append((policy, g(child, F(1, 4), F(3, 4))))
    minimum = min(value for _, value in all_values)
    assert [policy for policy, value in all_values if value == minimum] == [
        qs_by_state
    ]
    return {
        "same_target_conditional_law_single_report_candidates": len(qs)
        * len(reports),
        "same_target_law_examples": examples,
        "independent_state_reports_complete_policies": len(all_values),
        "unique_optimal_state_reports": [str(value) for value in qs_by_state],
        "independent_state_reports_minimum_W": str(minimum),
    }


def target_revealed_before_nonlinearity() -> dict:
    q = F(3, 4)

    def nested_value(p: F) -> F:
        # Report is committed at F0; F1 reveals Y; F2 scores that old report.
        return q * g(1 + (p - 1) ** 2) + (1 - q) * g(1 + p**2)

    truth, alternative = q, F(7, 8)
    truth_flat = 1 + brier_risk(truth, q)
    alternative_flat = 1 + brier_risk(alternative, q)
    truth_nested = nested_value(truth)
    alternative_nested = nested_value(alternative)
    assert truth_flat == F(19, 16)
    assert alternative_flat == F(77, 64)
    assert truth_nested == F(243, 451)
    assert alternative_nested == F(4091, 7611)
    assert truth_nested - alternative_nested == F(4432, 3432561)
    derivative_at_truth = q * 2 * (truth - 1) / (2 + (truth - 1) ** 2) ** 2
    derivative_at_truth += (1 - q) * 2 * truth / (2 + truth**2) ** 2
    assert derivative_at_truth < 0
    return {
        "target_probability": str(q),
        "alternative_report": str(alternative),
        "flat_truth_W": str(truth_flat),
        "flat_alternative_W": str(alternative_flat),
        "nested_truth_W": str(truth_nested),
        "nested_alternative_W": str(alternative_nested),
        "nested_truth_minus_alternative": str(truth_nested - alternative_nested),
        "nested_derivative_at_truth": str(derivative_at_truth),
        "Y_revealed_at_F1_report_committed_at_F0": True,
        "same_arithmetic_also_shows_shared_report_misspecification": True,
    }


def hidden_target_generated_samples_nesting() -> dict:
    q = F(3, 4)
    reports = tuple(F(index, 20) for index in range(21))
    conditional_packets = []
    values = []
    tuple_target_count = 0
    for p in reports:
        nested = F(0)
        flat = F(0)
        for pair in product((0, 1), repeat=2):
            pair_probability = F(1)
            for value in pair:
                pair_probability *= p if value else 1 - p
            score_mean = F(0)
            for y in (0, 1):
                score = F(int(pair[0] == pair[1])) - sum(
                    F(int(value == y)) for value in pair
                )
                assert score in (F(-1), F(1))
                target_probability = q if y else 1 - q
                score_mean += target_probability * score
                flat += pair_probability * target_probability * (3 + score)
                tuple_target_count += 1
            # F1 reveals only generated Z1, Z2. The independent Y is still hidden.
            nested += pair_probability * g(3 + score_mean)
            if p == 0:
                conditional_packets.append(
                    {
                        "pair": list(pair),
                        "conditional_score_mean": str(score_mean),
                        "g_of_conditional_inverse_mean": str(g(3 + score_mean)),
                    }
                )
        polynomial = F(7, 9) - F(2, 9) * p + F(10, 63) * p**2
        assert nested == polynomial
        assert flat == F(7, 2) - 3 * p + 2 * p**2
        values.append((p, nested, flat))
    optimum = F(7, 10)
    minimum = min(value for _, value, _ in values)
    assert [p for p, value, _ in values if value == minimum] == [optimum]
    assert F(-2, 9) + F(20, 63) * optimum == 0
    assert F(20, 63) > 0
    assert minimum == F(7, 10)
    truth_row = next(row for row in values if row[0] == q)
    optimum_row = next(row for row in values if row[0] == optimum)
    assert truth_row[1] == F(353, 504)
    assert truth_row[1] - optimum_row[1] == F(1, 2520)
    assert truth_row[2] == F(19, 8)
    assert optimum_row[2] == F(119, 50)
    assert optimum_row[2] - truth_row[2] == F(1, 200)
    return {
        "target_probability": str(q),
        "reports_on_complete_declared_grid": len(reports),
        "tuple_target_terms_enumerated_including_zero_probability": tuple_target_count,
        "all_four_conditional_generated_pair_laws": conditional_packets,
        "nested_polynomial_coefficients": ["7/9", "-2/9", "10/63"],
        "strict_global_quadratic_optimum": str(optimum),
        "nested_W_at_truth": str(truth_row[1]),
        "nested_W_at_global_optimum": str(optimum_row[1]),
        "nested_improvement": str(truth_row[1] - optimum_row[1]),
        "flat_proper_W_at_truth": str(truth_row[2]),
        "flat_proper_W_at_nested_optimum": str(optimum_row[2]),
        "flat_proper_degradation": str(optimum_row[2] - truth_row[2]),
        "target_is_not_revealed_at_intermediate_information_time": True,
    }


def linear_recursion_weighting() -> dict:
    constant_beta_identities = 0
    for q, p in product(
        (F(1, 4), F(1, 2), F(3, 4)),
        tuple(F(index, 8) for index in range(9)),
    ):
        beta0, beta1 = F(3, 4), F(1, 2)
        nested = sum(
            (q if y else 1 - q)
            * g(1 + (p - y) ** 2, F(0), beta1)
            for y in (0, 1)
        )
        nested = g(nested, F(0), beta0)
        assert nested == (1 + brier_risk(p, q)) / (beta0 * beta1)
        constant_beta_identities += 1
    q, truth, tilted = F(1, 2), F(1, 2), F(2, 3)

    def value(p: F) -> F:
        return sum(
            (q if y else 1 - q)
            * g(1 + (p - y) ** 2, F(0), F(1, 2) if y else F(1))
            for y in (0, 1)
        )

    assert value(truth) == F(15, 8)
    assert value(tilted) == F(11, 6)
    assert value(truth) - value(tilted) == F(1, 24)
    return {
        "constant_beta_tower_identities": constant_beta_identities,
        "state_dependent_target_weighted_counterexample": {
            "truth_probability": str(q),
            "inverse_beta_weights_y0_y1": ["1", "2"],
            "unique_weighted_Brier_optimum": str(tilted),
            "W_at_truth": str(value(truth)),
            "W_at_tilted_optimum": str(value(tilted)),
            "difference": str(value(truth) - value(tilted)),
        },
    }


def exact_calibration_constraint_example() -> dict:
    q = F(3, 4)
    cap = F(1, 200)
    # Binary identity-kernel excess proper risk is exactly 2 (p-q)^2.
    candidates = tuple(F(index, 20) for index in range(21))
    feasible = [p for p in candidates if 2 * (p - q) ** 2 <= cap]
    assert feasible == [F(7, 10), F(3, 4), F(4, 5)]
    for p in feasible:
        distance_squared = (p - q) ** 2 + ((1 - p) - (1 - q)) ** 2
        assert distance_squared <= cap
    zero_cap = [p for p in candidates if 2 * (p - q) ** 2 <= 0]
    assert zero_cap == [q]
    return {
        "identity_kernel_calibration_excess_cap": str(cap),
        "finite_candidates": len(candidates),
        "feasible_candidates": [str(value) for value in feasible],
        "zero_excess_cap_unique_law": str(q),
        "scope": (
            "Exact known-q finite reference. No fitted neural endpoint, "
            "finite-sample population certificate, or optimization claim."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Existing proof receipts are not overwritten")
    result = {
        "schema": "hepta.recursive-properness.finite-check.v1",
        "status": "all_declared_exact_checks_passed",
        "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "fixed_information_sufficient_examples": fixed_information_sufficient_examples(),
        "target_revelation_counterexample": target_revealed_before_nonlinearity(),
        "generated_particle_filtration_counterexample": hidden_target_generated_samples_nesting(),
        "linear_recursion": linear_recursion_weighting(),
        "explicit_calibration_constraint": exact_calibration_constraint_example(),
        "scope": {
            "torch_imports": 0,
            "neural_forward_calls": 0,
            "autograd_calls": 0,
            "optimizer_steps": 0,
            "random_draws": 0,
            "frozen_experiment_source_changes": 0,
            "sufficient_conditions_are_not_empirically_verified_for_actual_Hepta": True,
            "global_neural_optimality_claim": False,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output.resolve()),
                "sha256": sha256(args.output.read_bytes()).hexdigest(),
                "status": result["status"],
            }
        )
    )


if __name__ == "__main__":
    main()
