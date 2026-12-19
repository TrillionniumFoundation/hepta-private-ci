#!/usr/bin/env python3
"""Exact, dependency-free witnesses for the NDU output-control formulation.

These are mathematical/model-contract checks. They do not execute the Rust
selector, train a neural model, or demonstrate multimodal generation quality.
Run with --output PATH to save a machine-readable receipt.
"""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path


def scalar(value: F | int) -> dict[str, float | str]:
    value = F(value)
    return {"exact": str(value), "decimal": float(value)}


def qform(weights: tuple[F, F], matrix: tuple[tuple[F, F], ...]) -> F:
    return sum(
        weights[row] * matrix[row][column] * weights[column]
        for row in range(2)
        for column in range(2)
    )


def merton_special_case() -> dict:
    excess = (F(1, 10), F(1, 5))
    covariance = ((F(1, 5), F(1, 20)), (F(1, 20), F(3, 10)))
    gamma = F(2)
    determinant = (
        covariance[0][0] * covariance[1][1]
        - covariance[0][1] * covariance[1][0]
    )
    assert covariance[0][0] > 0 and determinant > 0
    optimum = (
        (covariance[1][1] * excess[0] - covariance[0][1] * excess[1])
        / (gamma * determinant),
        (-covariance[1][0] * excess[0] + covariance[0][0] * excess[1])
        / (gamma * determinant),
    )
    gradient = tuple(
        excess[row]
        - gamma * sum(covariance[row][col] * optimum[col] for col in range(2))
        for row in range(2)
    )
    assert gradient == (F(0), F(0))

    def objective(weights: tuple[F, F]) -> F:
        return sum(excess[i] * weights[i] for i in range(2)) - (
            gamma * qform(weights, covariance) / 2
        )

    # The global certificate is the exact negative quadratic difference;
    # sampled probes below check arithmetic only, not globality by sampling.
    for probe in ((F(0), F(0)), (F(1), F(0)), (F(-1), F(2))):
        delta = tuple(probe[i] - optimum[i] for i in range(2))
        difference = objective(probe) - objective(optimum)
        assert difference == -gamma * qform(delta, covariance) / 2
        assert difference < 0
    return {
        "scope": "constant-coefficient positive-wealth CRRA special case",
        "optimum_risky_weights": [scalar(x) for x in optimum],
        "gradient": [scalar(x) for x in gradient],
        "objective": scalar(objective(optimum)),
        "certificate": "F(w)-F(w*) = -gamma/2 (w-w*)^T Sigma (w-w*)",
        "general_generative_optimality_claim": False,
    }


def recursive_merton_hamiltonian() -> dict:
    # This is a given local value-function jet, not a computed HJB solution.
    wealth, value_w, value_ww = F(2), F(3), F(-4)
    value_p, value_wp = F(2), F(1, 4)
    excess, sigma, preference_sigma, eta = F(1), F(1), F(1), F(1, 2)
    z_slope = wealth * value_w * sigma
    z_intercept = preference_sigma * value_p
    linear = (
        wealth * value_w * excess
        + wealth * sigma * preference_sigma * value_wp
        - eta * z_slope * z_intercept
    )
    quadratic = (
        wealth**2 * value_ww * sigma**2 / 2
        - eta * z_slope**2 / 2
    )
    constant = -eta * z_intercept**2 / 2
    optimum = -linear / (2 * quadratic)
    assert (linear, quadratic, constant) == (F(1, 2), F(-17), F(-1))
    assert quadratic < 0 and optimum == F(1, 68)
    assert linear + 2 * quadratic * optimum == 0

    def objective(weight: F) -> F:
        return quadratic * weight**2 + linear * weight + constant

    no_recursive_risk = -(value_w * excess + sigma * preference_sigma * value_wp) / (
        wealth * value_ww * sigma**2
    )
    no_preference_or_recursive_risk = -value_w * excess / (
        wealth * value_ww * sigma**2
    )
    assert no_recursive_risk == F(13, 32)
    assert no_preference_or_recursive_risk == F(3, 8)
    for probe in (F(-1), F(0), F(1), no_recursive_risk, no_preference_or_recursive_risk):
        # Strict negative curvature supplies globality for this Hamiltonian.
        # These probes check the arithmetic of the complete-square identity.
        difference = objective(probe) - objective(optimum)
        assert difference == quadratic * (probe - optimum) ** 2
        assert difference < 0
    return {
        "scope": "unconstrained local financial Hamiltonian at a supplied smooth-value jet; not an HJB solution",
        "recursive_driver_control_term": "-eta * |Z|^2 / 2",
        "wealth": scalar(wealth),
        "value_derivatives": {
            "V_W": scalar(value_w), "V_WW": scalar(value_ww),
            "V_P": scalar(value_p), "V_WP": scalar(value_wp),
        },
        "excess_return": scalar(excess),
        "wealth_sigma": scalar(sigma),
        "preference_sigma": scalar(preference_sigma),
        "eta": scalar(eta),
        "quadratic_coefficient": scalar(quadratic),
        "linear_coefficient": scalar(linear),
        "constant_from_recursive_risk": scalar(constant),
        "unique_hamiltonian_maximizer": scalar(optimum),
        "maximizer_after_removing_recursive_risk": scalar(no_recursive_risk),
        "maximizer_after_also_removing_preference_hedge": scalar(no_preference_or_recursive_risk),
        "certificate": "H(pi)-H(pi*) = -17 * (pi-pi*)^2",
        "general_generative_optimality_claim": False,
    }


def allocation_clock_counterexample() -> dict:
    rows = []
    for first in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
        second = 1 - first
        mixture_variance = first**2 + second**2
        time_variance = first + second
        assert time_variance == 1
        rows.append(
            {
                "weights": [scalar(first), scalar(second)],
                "linear_gain_mixture_variance": scalar(mixture_variance),
                "independent_time_allocation_variance": scalar(time_variance),
            }
        )
    assert rows[2]["linear_gain_mixture_variance"] == scalar(F(1, 2))
    return {
        "assumptions": "two independent unit-variance Brownian processes; unit external horizon",
        "time_allocation_total_process_time": scalar(1),
        "cost_warning": "gain mixing usually needs both full process increments; this is not an equal-compute benchmark",
        "mean_under_both_models": scalar(1),
        "rows": rows,
        "claim": "mixing increments and allocating process time are different actuators",
    }


def full_cap_rejection_counterexample() -> dict:
    utility, cost, cap, budget = F(1), F(2), F(1), F(1)
    # Source-level trace of the rejection branch in output_portfolio.rs:
    # attempt the cap, then discard the candidate if its cost exceeds budget.
    attempted_weight = cap
    selected_weight = attempted_weight if attempted_weight * cost <= budget else F(0)
    feasible_weight = budget / cost
    assert selected_weight == 0
    assert feasible_weight * cost <= budget
    assert feasible_weight <= cap
    assert feasible_weight * utility > selected_weight * utility
    return {
        "source_commit": "5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a",
        "source_path": "codex-rs/hepta-ndu/src/output_portfolio.rs",
        "rust_binary_executed": False,
        "kind": "exact source-level counterexample, not a Rust integration test",
        "candidate": {"utility": scalar(utility), "cost": scalar(cost), "cap": scalar(cap)},
        "resource_budget": scalar(budget),
        "source_algorithm_utility": scalar(selected_weight * utility),
        "feasible_alternative_utility": scalar(feasible_weight * utility),
    }


def covariance_admission_counterexample() -> dict:
    rho = F(9, 10)
    diagonal = F(1)
    off_diagonal_sum = 2 * rho
    eigenvalues = (1 + 2 * rho, 1 - rho, 1 - rho)
    assert all(value > 0 for value in eigenvalues)
    assert diagonal < off_diagonal_sum
    return {
        "matrix": [[scalar(1 if i == j else rho) for j in range(3)] for i in range(3)],
        "eigenvalues": [scalar(value) for value in eigenvalues],
        "positive_definite": True,
        "diagonal_dominance_profile_admits": False,
        "kind": "conservative domain restriction, not evidence that the matrix is indefinite",
    }


def hard_budget_counterexample() -> dict:
    cheap_cost, costly_cost, budget = F(1), F(3), F(2)
    cheap_utility, costly_utility = F(0), F(1)
    costly_probability = (budget - cheap_cost) / (costly_cost - cheap_cost)
    relaxed_value = costly_probability * costly_utility
    dual_lambda = F(1, 2)
    dual_value = dual_lambda * budget + max(
        cheap_utility - dual_lambda * cheap_cost,
        costly_utility - dual_lambda * costly_cost,
    )
    assert relaxed_value == dual_value == F(1, 2)
    assert costly_cost > budget
    return {
        "atomic_actions": [
            {"cost": scalar(cheap_cost), "utility": scalar(cheap_utility)},
            {"cost": scalar(costly_cost), "utility": scalar(costly_utility)},
        ],
        "budget": scalar(budget),
        "pathwise_feasible_optimum": scalar(0),
        "expected_budget_relaxation_optimum": scalar(relaxed_value),
        "relaxed_probability_of_exceeding_budget": scalar(costly_probability),
        "dual_minimizer": scalar(dual_lambda),
    }


def feedback_counterexample() -> dict:
    # Two equally likely task types. A first unit-cost observation identifies
    # the type; a second unit-cost refinement succeeds iff it matches that type.
    # Both schedules spend exactly two units, so feedback alone differs.
    types = ("text", "audio")
    committed = max(
        sum(F(int(action == task_type), 2) for task_type in types)
        for action in types
    )
    adaptive = sum(F(1, 2) for _ in types)
    assert committed == F(1, 2) and adaptive == 1
    return {
        "scope": "two-step finite model with informative intermediate feedback",
        "budget_for_both": 2,
        "best_committed_schedule_value": scalar(committed),
        "feedback_value": scalar(adaptive),
        "trained_or_real_multimodal_result": False,
    }


def encoder_aliasing_counterexample() -> dict:
    # Equal-probability inputs require different deterministic outputs but have
    # exactly the same encoded state. Randomization cannot beat the Bayes bound.
    best_accuracy = F(1, 2)
    for probability_of_first_output in (F(0), F(1, 4), F(1, 2), F(1)):
        accuracy = (
            probability_of_first_output + (1 - probability_of_first_output)
        ) / 2
        assert accuracy == best_accuracy
    return {
        "encoder": "E(x_a)=E(x_b)",
        "required_outputs": "y_a != y_b with equal input prior",
        "maximum_average_accuracy_from_code_alone": scalar(best_accuracy),
        "scope": "decoder/controller sees only the aliased code and fresh randomness",
    }


def privileged_lookahead_counterexample() -> dict:
    # The hidden fair bit is never observed before the terminal guess.
    hidden = (0, 1)
    pay = F(3, 4)
    oracle = sum(F(max(int(a == h) for a in hidden), 2) for h in hidden)
    admissible = max(sum(F(int(a == h), 2) for h in hidden) for a in hidden)
    for probability_of_zero in (F(0), F(1, 4), F(1, 2), F(1)):
        randomized = (probability_of_zero + 1 - probability_of_zero) / 2
        assert randomized == admissible
    privileged_continue, causal_continue, stop = oracle - pay, admissible - pay, F(0)
    assert oracle == 1 and admissible == F(1, 2)
    assert privileged_continue > stop > causal_continue
    return {
        "scope": "fixed information, unobserved equiprobable bit, risk-neutral two-stage control",
        "future_observation": "constant; no reward or hidden bit is revealed before the terminal action",
        "training_only_label_use_is_test_leakage": False,
        "oracle_expected_maximum": scalar(oracle),
        "best_information_admissible_expected_reward": scalar(admissible),
        "continuation_utility_cost": scalar(pay),
        "privileged_continuation_label": scalar(privileged_continue),
        "causal_continuation_value": scalar(causal_continue),
        "privileged_label_selected_action": "continue",
        "optimal_deployable_action": "stop",
        "deployable_regret_if_following_privileged_label": scalar(-causal_continue),
        "repair": "Choose the future action with a frozen target-free policy, then score that chosen path using training targets; conditional regression is policy evaluation, not an exact optimality certificate.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = {
        "schema": "hepta.ndu.output-portfolio.mathematical-witnesses.v3",
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "evidence_type": "exact rational algebra and finite-model enumeration",
        "stochastic_neural_training": False,
        "checks": {
            "merton_special_case": merton_special_case(),
            "recursive_merton_hamiltonian": recursive_merton_hamiltonian(),
            "allocation_clock_counterexample": allocation_clock_counterexample(),
            "full_cap_rejection_counterexample": full_cap_rejection_counterexample(),
            "covariance_admission_counterexample": covariance_admission_counterexample(),
            "hard_budget_counterexample": hard_budget_counterexample(),
            "feedback_counterexample": feedback_counterexample(),
            "encoder_aliasing_counterexample": encoder_aliasing_counterexample(),
            "privileged_lookahead_counterexample": privileged_lookahead_counterexample(),
        },
    }
    encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
        print(json.dumps({"output": str(args.output), "checks_passed": len(report["checks"])}))
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
