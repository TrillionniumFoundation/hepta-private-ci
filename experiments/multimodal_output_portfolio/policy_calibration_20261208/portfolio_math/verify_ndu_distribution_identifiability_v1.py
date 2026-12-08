"""Exact finite witnesses for a narrowly scoped distribution-identification appendix.

This file uses only the Python standard library. It imports no project solver,
Torch, model, scoring implementation, or scientific dataset. Logarithms of
positive rationals are represented by formal prime-factor identities; checking
that such an expression is syntactically zero proves the stated identity, not
an arbitrary numerical ordering of transcendental numbers.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


@dataclass(frozen=True)
class LogExpression:
    constant: F = F(0)
    coefficients: dict[int, F] = field(default_factory=dict)

    def __add__(self, other: LogExpression) -> LogExpression:
        result = dict(self.coefficients)
        for prime, coefficient in other.coefficients.items():
            result[prime] = result.get(prime, F(0)) + coefficient
            if result[prime] == 0:
                del result[prime]
        return LogExpression(self.constant + other.constant, result)

    def __neg__(self) -> LogExpression:
        return self.scaled(F(-1))

    def __sub__(self, other: LogExpression) -> LogExpression:
        return self + (-other)

    def scaled(self, coefficient: F) -> LogExpression:
        return LogExpression(
            self.constant * coefficient,
            {
                prime: value * coefficient
                for prime, value in self.coefficients.items()
                if value * coefficient != 0
            },
        )

    def is_zero(self) -> bool:
        return self.constant == 0 and not self.coefficients

    def packet(self) -> dict:
        return {
            "constant": str(self.constant),
            "natural_log_prime_coefficients": {
                str(prime): str(value)
                for prime, value in sorted(self.coefficients.items())
            },
        }


def factor_integer(number: int) -> dict[int, int]:
    if number < 1:
        raise ValueError("Only positive integers can be factorized")
    result = {}
    divisor = 2
    while divisor * divisor <= number:
        while number % divisor == 0:
            result[divisor] = result.get(divisor, 0) + 1
            number //= divisor
        divisor += 1
    if number > 1:
        result[number] = result.get(number, 0) + 1
    return result


def log_rational(number: F) -> LogExpression:
    if number <= 0:
        raise ValueError("Log domain is strictly positive")
    result = {}
    for sign, integer in ((1, number.numerator), (-1, number.denominator)):
        for prime, power in factor_integer(integer).items():
            result[prime] = result.get(prime, F(0)) + sign * power
            if result[prime] == 0:
                del result[prime]
    return LogExpression(F(0), result)


def total(expressions) -> LogExpression:
    result = LogExpression()
    for expression in expressions:
        result = result + expression
    return result


def kl(left: tuple[F, ...], right: tuple[F, ...]) -> LogExpression:
    if len(left) != len(right) or sum(left) != 1 or sum(right) != 1:
        raise ValueError("Probability vectors must have the same finite domain")
    if any(value < 0 for value in left) or any(value <= 0 for value in right):
        raise ValueError("The reference must have full support")
    return total(
        log_rational(p / q).scaled(p)
        for p, q in zip(left, right, strict=True)
        if p != 0
    )


def cross_entropy(q: tuple[F, ...], p: tuple[F, ...]) -> LogExpression:
    if any(value <= 0 for value in p):
        raise ValueError("This witness uses strictly positive reports")
    return total(
        (-log_rational(report)).scaled(truth)
        for truth, report in zip(q, p, strict=True)
    )


def quadratic(left: tuple[F, ...], matrix, right: tuple[F, ...]) -> F:
    return sum(
        left[i] * matrix[i][j] * right[j]
        for i in range(len(left))
        for j in range(len(right))
    )


def matching_observer_witness() -> dict:
    q = (F(3, 4), F(1, 4))
    f = tuple(q[i] / 2 + (1 - q[i]) for i in range(2))
    assert f == (F(5, 8), F(7, 8))
    grid = tuple(F(index, 8) for index in range(9))
    values = [(p, p * f[0] + (1 - p) * f[1]) for p in grid]
    minimum = min(value for _, value in values)
    assert [p for p, value in values if value == minimum] == [F(1)]
    reported_truth = sum(q_i * f_i for q_i, f_i in zip(q, f, strict=True))
    assert reported_truth == F(11, 16)
    assert 1 / minimum == F(8, 5) > F(16, 11) == 1 / reported_truth
    uniform_f = tuple(F(1, 2) / 2 + F(1, 2) for _ in range(2))
    assert all(
        p * uniform_f[0] + (1 - p) * uniform_f[1] == F(3, 4)
        for p in grid
    )
    proper_loss_direction_at_truth = -sum((F(1), F(-1)))
    reward_direction = f[0] - f[1]
    assert proper_loss_direction_at_truth == 0
    assert reward_direction == F(-1, 4)
    return {
        "truth": [str(value) for value in q],
        "fixed_inverse_payoffs": [str(value) for value in f],
        "probability_grid_size": len(grid),
        "unique_grid_mode": "1",
        "harmonic_value_at_truth": str(1 / reported_truth),
        "harmonic_value_at_mode": str(1 / minimum),
        "harmonic_i_quarter_beta_three_quarters_at_truth": str(
            F(1, 4) + F(3, 4) / reported_truth
        ),
        "harmonic_i_quarter_beta_three_quarters_at_mode": str(
            F(1, 4) + F(3, 4) / minimum
        ),
        "uniform_truth_all_nine_reports_tie": True,
        "likelihood_plus_linear_risk_direction_at_truth_alpha_one": str(
            proper_loss_direction_at_truth + reward_direction
        ),
    }


def proper_logarithmic_identities() -> dict:
    reports = [
        (F(first, 8), F(second, 8), F(8 - first - second, 8))
        for first in range(1, 8)
        for second in range(1, 8 - first)
    ]
    checked = 0
    for q, p in product(reports, repeat=2):
        difference = cross_entropy(q, p) - cross_entropy(q, q) - kl(q, p)
        assert difference.is_zero()
        checked += 1
    return {
        "positive_three_class_report_population": len(reports),
        "cross_entropy_entropy_KL_formal_log_identities": checked,
        "ordering_scope": (
            "Strict propriety follows from the appendix's analytic KL inequality; "
            "this checker certifies exact logarithmic decomposition only"
        ),
    }


def proper_kernel_and_sampler_witnesses() -> dict:
    identity = ((F(1), F(0)), (F(0), F(1)))
    grid = [F(index, 8) for index in range(9)]
    proper_pairs = 0
    estimator_laws = 0
    fully_enumerated_outcomes = 0
    smallest_sample_score = None
    largest_sample_score = None
    for p0, q0 in product(grid, repeat=2):
        p, q = (p0, 1 - p0), (q0, 1 - q0)
        predicted = quadratic(p, identity, p) - 2 * quadratic(p, identity, q)
        truth = -quadratic(q, identity, q)
        distance = sum((a - b) ** 2 for a, b in zip(p, q, strict=True))
        assert predicted - truth == distance
        assert (distance == 0) == (p == q)
        proper_pairs += 1
        for particles in (2, 3):
            expected = F(0)
            for generated in product(range(2), repeat=particles):
                generated_probability = F(1)
                for category in generated:
                    generated_probability *= p[category]
                within = F(
                    sum(
                        identity[generated[i]][generated[j]]
                        for i in range(particles)
                        for j in range(particles)
                        if i != j
                    ),
                    particles * (particles - 1),
                )
                for target in range(2):
                    sample_score = within - F(2, particles) * sum(
                        identity[category][target] for category in generated
                    )
                    assert F(-2) <= sample_score <= 1
                    terminal = 1 / (3 + sample_score)
                    assert F(1, 4) <= terminal <= 1
                    weight = generated_probability * q[target]
                    expected += weight * sample_score
                    smallest_sample_score = (
                        sample_score
                        if smallest_sample_score is None
                        else min(smallest_sample_score, sample_score)
                    )
                    largest_sample_score = (
                        sample_score
                        if largest_sample_score is None
                        else max(largest_sample_score, sample_score)
                    )
                    fully_enumerated_outcomes += 1
            assert expected == predicted
            assert 3 + expected == 3 + predicted
            estimator_laws += 1
    tuples = list(product(range(2), repeat=2))
    additive = tuple(
        tuple(F(int(a[0] == b[0]) + int(a[1] == b[1]), 2) for b in tuples)
        for a in tuples
    )
    correlated = (F(1, 2), F(0), F(0), F(1, 2))
    anticorrelated = (F(0), F(1, 2), F(1, 2), F(0))
    difference = tuple(
        a - b for a, b in zip(correlated, anticorrelated, strict=True)
    )
    assert quadratic(difference, additive, difference) == 0
    joint_identity = tuple(
        tuple(F(int(i == j)) for j in range(4)) for i in range(4)
    )
    assert quadratic(difference, joint_identity, difference) == 1
    return {
        "proper_expected_score_pairs": proper_pairs,
        "independent_K_two_or_three_sampler_laws": estimator_laws,
        "all_tuple_target_outcomes_including_zero_probability": fully_enumerated_outcomes,
        "observed_sample_score_range": [
            str(smallest_sample_score),
            str(largest_sample_score),
        ],
        "proven_generic_sample_score_bounds": ["-2", "1"],
        "c_three_positive_terminal_bounds": ["1/4", "1"],
        "equal_marginals_additive_kernel_joint_distance": "0",
        "same_joint_pair_full_identity_kernel_distance": "1",
    }


def gibbs_formal_identity_witness() -> dict:
    prior = (F(1, 2), F(1, 3), F(1, 6))
    rational_boltzmann = tuple(F(1, 2) ** index for index in range(3))
    normalizer_without_exp_minus_one = sum(
        prior[index] * rational_boltzmann[index] for index in range(3)
    )
    assert normalizer_without_exp_minus_one == F(17, 24)
    optimum = tuple(
        prior[index]
        * rational_boltzmann[index]
        / normalizer_without_exp_minus_one
        for index in range(3)
    )
    assert optimum == (F(12, 17), F(4, 17), F(1, 17))
    risk = tuple(
        LogExpression(F(1)) + log_rational(F(2)).scaled(F(index))
        for index in range(3)
    )
    minimum = LogExpression(F(1)) - log_rational(
        normalizer_without_exp_minus_one
    )
    reports = [
        (F(first, 8), F(second, 8), F(8 - first - second, 8))
        for first in range(9)
        for second in range(9 - first)
    ]
    reports.append(optimum)
    for p in reports:
        objective = total(
            risk[index].scaled(p[index]) for index in range(3)
        ) + kl(p, prior)
        assert (objective - minimum - kl(p, optimum)).is_zero()
    stationarity = [
        risk[index]
        + log_rational(optimum[index] / prior[index])
        + LogExpression(F(1))
        for index in range(3)
    ]
    assert all(
        (expression - stationarity[0]).is_zero() for expression in stationarity
    )
    return {
        "prior": [str(value) for value in prior],
        "risk_definition": "f_i = 1 + i log(2), i = 0,1,2; tau = 1",
        "exact_gibbs_distribution": [str(value) for value in optimum],
        "Z_without_exp_minus_one": str(normalizer_without_exp_minus_one),
        "exact_optimal_objective": minimum.packet(),
        "grid_and_optimum_objective_gap_KL_identities": len(reports),
        "stationarity_coordinates": len(stationarity),
        "no_transcendental_numeric_comparison_used": True,
    }


def recursive_placement_and_population_witnesses() -> dict:
    def g(value: F) -> F:
        return value / (F(3, 4) + value / 4)

    nested_child_penalty = g(g(F(1) + 1))
    same_penalty_moved_to_root = g(g(F(1)) + 1)
    same_penalty_after_root = g(g(F(1))) + 1
    assert nested_child_penalty == F(32, 23)
    assert same_penalty_moved_to_root == F(8, 5)
    assert same_penalty_after_root == 2
    candidate_a = (F(1, 4), F(1))
    candidate_b = (F(1, 2), F(1, 2))
    mean_w_a, mean_w_b = sum(candidate_a) / 2, sum(candidate_b) / 2
    mean_u_a = sum(1 / value for value in candidate_a) / 2
    mean_u_b = sum(1 / value for value in candidate_b) / 2
    assert mean_w_b < mean_w_a
    assert mean_u_a > mean_u_b
    return {
        "nested_child_penalty_W": str(nested_child_penalty),
        "same_penalty_inside_root_W": str(same_penalty_moved_to_root),
        "same_penalty_after_root_W": str(same_penalty_after_root),
        "outer_population_A": {
            "W": [str(value) for value in candidate_a],
            "mean_W": str(mean_w_a),
            "mean_U": str(mean_u_a),
        },
        "outer_population_B": {
            "W": [str(value) for value in candidate_b],
            "mean_W": str(mean_w_b),
            "mean_U": str(mean_u_b),
        },
        "min_mean_W_and_max_mean_U_choose_different_available_candidates": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("A proof receipt must not overwrite prior evidence")
    result = {
        "schema": "hepta.fixed-observer-distribution-identification.finite-check.v1",
        "status": "all_declared_exact_checks_passed",
        "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "fixed_observer_counterexample": matching_observer_witness(),
        "proper_log_score": proper_logarithmic_identities(),
        "proper_kernel": proper_kernel_and_sampler_witnesses(),
        "KL_regularized_gibbs": gibbs_formal_identity_witness(),
        "recursive_placement_and_population": recursive_placement_and_population_witnesses(),
        "scientific_scope": {
            "torch_imports": 0,
            "neural_forward_calls": 0,
            "autograd_calls": 0,
            "optimizer_steps": 0,
            "random_draws": 0,
            "original_experimental_source_changes": 0,
            "general_neural_global_optimality_claim": False,
            "actual_model_distribution_collapse_claim": False,
            "formal_log_identities_are_not_numeric_real_ordering_certificates": True,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, sort_keys=True, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output.resolve()),
                "sha256": sha256(args.output.read_bytes()).hexdigest(),
                "status": result["status"],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
