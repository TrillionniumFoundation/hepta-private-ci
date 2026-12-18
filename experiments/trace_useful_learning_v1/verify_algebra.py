#!/usr/bin/env python3
"""Offline algebra checks; not a model-efficacy or training-speed benchmark."""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform

import numpy as np


Q24 = 1 << 24
TOLERANCE = 1e-9


def moments_q48(features, targets):
    """Independent integer oracle for unit-weight, bias-one V1 moments."""
    width, outputs = len(features[0]) + 1, len(targets[0])
    gram = [[0] * width for _ in range(width)]
    rhs = [[0] * width for _ in range(outputs)]
    for features_row, targets_row in zip(features, targets, strict=True):
        augmented = [int(value) for value in features_row] + [Q24]
        for i, x in enumerate(augmented):
            for j, y in enumerate(augmented):
                gram[i][j] += x * y
            for action, target in enumerate(targets_row):
                rhs[action][i] += x * int(target)
    return np.array(gram, dtype=object), np.array(rhs, dtype=object)


def solve_head(gram, rhs, regularizer, prior):
    return np.linalg.solve(gram + regularizer, (rhs + prior @ regularizer).T).T


def weighted_rls(features, targets, weights, regularizer, prior, order):
    inverse, head = np.linalg.inv(regularizer), prior.copy()
    for index in order:
        feature, weight = features[index], weights[index]
        projected = inverse @ feature
        denominator = 1.0 + weight * feature @ projected
        head += np.outer(targets[index] - head @ feature, weight * projected / denominator)
        inverse -= weight * np.outer(projected, projected) / denominator
    return head


def assert_close(actual, expected, tolerance=TOLERANCE):
    difference = float(np.max(np.abs(actual - expected)))
    if not np.isfinite(difference) or difference > tolerance:
        raise AssertionError(f"Absolute residual {difference} exceeds {tolerance}")
    return difference


def randomized_checks(seed_count):
    maxima = dict.fromkeys([
        "q48_decoded_solver_difference", "unregularized_bias_merge_difference",
        "weighted_rls_batch_difference", "weighted_rls_permutation_difference",
        "protected_key_residual", "new_key_residual",
    ], 0.0)
    for seed in range(seed_count):
        rng = np.random.default_rng(seed)
        n, d, m = 192, 12, 5
        xq = rng.integers(-2 * Q24, 2 * Q24 + 1, (n, d))
        yq = rng.integers(-2 * Q24, 2 * Q24 + 1, (n, m))
        gq, hq = moments_q48(xq, yq)
        merged_g, merged_h = np.zeros_like(gq), np.zeros_like(hq)
        for indices in np.array_split(np.arange(n), 7):
            permutation = rng.permutation(m)
            shard_g, reordered_h = moments_q48(xq[indices], yq[indices][:, permutation])
            merged_g += shard_g
            merged_h += reordered_h[np.argsort(permutation)]
        if not np.array_equal(merged_g, gq) or not np.array_equal(merged_h, hq):
            raise AssertionError("Integer Q48 shard/permutation identity failed")
        if max(abs(int(v)) for v in gq.flat) > 2**70:
            raise AssertionError("V1 bound exceeded")
        x, y = np.column_stack((xq / Q24, np.ones(n))), yq / Q24
        g, h = np.asarray(gq, dtype=float) / Q24**2, np.asarray(hq, dtype=float) / Q24**2
        regularizer = np.diag([0.25] * d + [0.0])
        prior = rng.normal(scale=0.1, size=(m, d + 1))
        exact_head = solve_head(g, h, regularizer, prior)
        direct_head = solve_head(x.T @ x, y.T @ x, regularizer, prior)
        maxima["q48_decoded_solver_difference"] = max(
            maxima["q48_decoded_solver_difference"], assert_close(exact_head, direct_head)
        )
        merged_head = solve_head(
            np.asarray(merged_g, dtype=float) / Q24**2,
            np.asarray(merged_h, dtype=float) / Q24**2, regularizer, prior,
        )
        maxima["unregularized_bias_merge_difference"] = max(
            maxima["unregularized_bias_merge_difference"], assert_close(merged_head, exact_head)
        )
        # Weighted RLS is a derived extension, not a fractional-weight V1 payload.
        ridge = np.diag([0.25] * d + [0.1])
        weights = rng.uniform(0.05, 1.5, n)
        optimum = solve_head((x.T * weights) @ x, (y.T * weights) @ x, ridge, prior)
        for metric, order in (
            ("weighted_rls_batch_difference", np.arange(n)),
            ("weighted_rls_permutation_difference", rng.permutation(n)),
        ):
            online = weighted_rls(x, y, weights, ridge, prior, order)
            maxima[metric] = max(maxima[metric], assert_close(online, optimum))
        protected = rng.normal(size=(d, 4))
        projection = np.eye(d) - protected @ np.linalg.pinv(protected)
        new_keys, target = rng.normal(size=(d, 3)), rng.normal(size=(m, 3))
        edit = target @ np.linalg.pinv(projection @ new_keys)
        maxima["protected_key_residual"] = max(
            maxima["protected_key_residual"], assert_close(edit @ protected, np.zeros((m, 4)))
        )
        maxima["new_key_residual"] = max(
            maxima["new_key_residual"], assert_close(edit @ new_keys, target)
        )
    return maxima


def mean_weights_counterexample():
    ridge, prior = np.diag([1.0, 0.0]), np.zeros((1, 2))
    xa, ya = np.array([[-1.0, 1.0], [1.0, 1.0]]), np.array([[-1.0], [1.0]])
    xb, yb = np.array([[-2.0, 1.0], [2.0, 1.0]]), np.array([[-4.0], [4.0]])
    a = solve_head(xa.T @ xa, ya.T @ xa, ridge, prior)
    b = solve_head(xb.T @ xb, yb.T @ xb, ridge, prior)
    pooled = solve_head(xa.T @ xa + xb.T @ xb, ya.T @ xa + yb.T @ xb, ridge, prior)
    mean = (a + b) / 2
    assert_close(mean, np.array([[11 / 9, 0.0]]))
    assert_close(pooled, np.array([[18 / 11, 0.0]]))
    return {
        "client_a_slope": float(a[0, 0]), "client_b_slope": float(b[0, 0]),
        "equal_sample_mean_slope": float(mean[0, 0]),
        "pooled_single_prior_slope": float(pooled[0, 0]),
        "absolute_difference": float(abs(mean[0, 0] - pooled[0, 0])),
    }


def exact_normal_residual_bound():
    """Rational two-coordinate oracle for the Q72 residual scale and gap."""
    xq, yq = [[-Q24], [0], [Q24], [2 * Q24]], [[-Q24], [Q24], [2 * Q24], [3 * Q24]]
    gq, hq = moments_q48(xq, yq)
    coefficient_q, prior_q, lambda_q = [Q24 // 2, Q24 // 3], [Q24 // 4, -Q24 // 8], Q24 // 4
    residual_q = [
        sum(int(gq[i, j]) * coefficient_q[j] for j in range(2))
        + lambda_q * Q24 * (coefficient_q[i] - prior_q[i]) - int(hq[0, i]) * Q24
        for i in range(2)
    ]
    lam = Fraction(lambda_q, Q24)
    matrix = [[Fraction(int(gq[i, j]), Q24**2) + (lam if i == j else 0) for j in range(2)] for i in range(2)]
    rhs = [Fraction(int(hq[0, i]), Q24**2) + lam * Fraction(prior_q[i], Q24) for i in range(2)]
    det = matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0]
    inverse = [[matrix[1][1] / det, -matrix[0][1] / det], [-matrix[1][0] / det, matrix[0][0] / det]]
    optimum = [sum(inverse[i][j] * rhs[j] for j in range(2)) for i in range(2)]
    candidate = [Fraction(v, Q24) for v in coefficient_q]
    error = [candidate[i] - optimum[i] for i in range(2)]
    gap = sum(error[i] * matrix[i][j] * error[j] for i in range(2) for j in range(2))
    residual = [Fraction(v, Q24**3) for v in residual_q]
    residual_gap = sum(residual[i] * inverse[i][j] * residual[j] for i in range(2) for j in range(2))
    bound = Fraction(sum(v * v for v in residual_q), Q24**5 * lambda_q)
    if gap != residual_gap or not 0 <= gap <= bound:
        raise AssertionError("Exact Q72 residual gap identity/bound failed")
    upward_bound = float(bound)
    if Fraction.from_float(upward_bound) < bound:
        upward_bound = math.nextafter(upward_bound, math.inf)
    if Fraction.from_float(upward_bound) < bound:
        raise AssertionError("Outward-rounded rational bound failed")
    return {
        "scope": "Exact rational scalar-action oracle; not a call to the native solver",
        "q72_residual": [str(v) for v in residual_q],
        "gap_equals_residual_inverse_quadratic_form": True,
        "objective_gap": float(gap), "upper_gap_f64_outward": upward_bound,
        "integer_bound_denominator": "Q24**5 * lambda_q24",
        "requires": "Positive ridge on every coefficient, including bias",
    }


def spending_arithmetic():
    delta, trials = 0.05, 10_000
    spent = math.fsum(delta / (trial * (trial + 1)) for trial in range(1, trials + 1))
    assert_close(np.array([spent]), np.array([delta * trials / (trials + 1)]), 1e-14)
    return {
        "schedule": "alpha_t = delta / (t * (t + 1)), t >= 1",
        "total_risk_budget": delta, "trials": trials, "finite_spent": spent,
        "remaining_infinite_tail": delta / (trials + 1),
        "hoeffding_radius_n100_alpha005": math.sqrt(2 * math.log(1 / 0.05) / 100),
        "scope": "Arithmetic only; no evaluation independence or empirical calibration claim",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed-count", type=int, default=32)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.seed_count <= 1024:
        parser.error("--seed-count must be between 1 and 1024")
    result = {
        "schema": "hepta.trace-useful-learning.algebra.v1",
        "scope": "Offline algebra sanity checks, not native execution, learning efficacy, or speed evidence",
        "native_contract": "HeadStatisticsV1: Q24 inputs, Q48 unit-weight moments, appended Q24(1) bias",
        "derived_extension": "Weighted real-valued RLS; not an added V1 wire behavior",
        "python_version": platform.python_version(), "numpy_version": np.__version__,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "seed_count": args.seed_count, "absolute_tolerance": TOLERANCE,
        "exact_q48_shard_and_action_permutation_equalities": "pass",
        "max_abs_residuals": randomized_checks(args.seed_count),
        "mean_weights_counterexample": mean_weights_counterexample(),
        "normal_residual_bound": exact_normal_residual_bound(),
        "alpha_spending_arithmetic": spending_arithmetic(), "status": "pass",
    }
    encoded = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")


if __name__ == "__main__":
    main()
