#!/usr/bin/env python3
"""Exact deterministic identity checks, not training or a Rust execution.

No model source is imported; no RNG, sampling, or floating point is used.
Cases and ordering are frozen below. Every out-of-head-range result is retained.
"""
import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import os
from pathlib import Path

Q = 1 << 24
LIMIT = 8 * Q
I128_MAX = (1 << 127) - 1
BASE_COMMIT = "d8a26c1aac33956999375a1846f766b493e242ca"


def round_even(n, d):
    q, r = divmod(n, d)
    return q + int(2 * r > d or (2 * r == d and q % 2 != 0))


def fixtures():
    for index, (features, prior, b, p) in enumerate(product(
        product((-Q, 0, Q), repeat=2), product((-Q, 0, Q), repeat=3),
        (-LIMIT, -1, 0, 1, LIMIT), (1, Q, LIMIT)
    )):
        yield f"grid-{index:04d}", list(features), list(prior), b, p
    patterns = ([LIMIT] * 64, [-LIMIT] * 64,
                [LIMIT if i % 2 == 0 else -LIMIT for i in range(64)])
    for index, (features, prior_word, b, p) in enumerate(product(
        patterns, (-LIMIT, LIMIT), (-LIMIT, LIMIT), (1, LIMIT)
    )):
        yield f"boundary-{index:02d}", features, [prior_word] * 65, b, p


def review(case_id, features, prior, b, p):
    a = features + [Q]
    d = len(a)
    assert 2 <= d <= 65 and len(prior) == d and 1 <= p <= LIMIT
    assert all(abs(v) <= LIMIT for v in a + prior + [b]) and a[-1] == Q
    largest_bits = 0

    def checked(value):
        nonlocal largest_bits
        assert -I128_MAX - 1 <= value <= I128_MAX
        largest_bits = max(largest_bits, abs(value).bit_length())
        return value

    def checked_sum(values):
        total = 0
        for value in values:
            total = checked(total + checked(value))
        return total

    denominator = checked(p * Q + checked_sum(v * v for v in a))
    correction = checked(Q * b - checked_sum(v * w for v, w in zip(a, prior)))
    numerators = [checked(checked(w * denominator) + checked(v * correction))
                  for v, w in zip(a, prior)]
    exact_words = [F(n, denominator) for n in numerators]
    words = [round_even(n, denominator) for n in numerators]
    assert words == [round(value) for value in exact_words]

    # Independently construct the entire real normal matrix and RHS.
    x, theta0, y, lam = [F(v, Q) for v in a], [F(v, Q) for v in prior], F(b, Q), F(p, Q)
    theta = [value / Q for value in exact_words]
    matrix = [[x[i] * x[j] + (lam if i == j else 0) for j in range(d)] for i in range(d)]
    rhs = [x[i] * y + lam * theta0[i] for i in range(d)]
    assert all(sum(matrix[i][j] * theta[j] for j in range(d)) == rhs[i] for i in range(d))

    remainder = [checked(n - checked(denominator * t)) for n, t in zip(numerators, words)]
    assert all(2 * abs(r) <= denominator for r in remainder)
    squared_numerator = checked_sum(r * r for r in remainder)
    squared_denominator = checked(denominator * denominator)
    squared_error = sum((F(t) - exact) ** 2 for t, exact in zip(words, exact_words))
    assert squared_error == F(squared_numerator, squared_denominator) <= F(d, 4)
    direct_bound = next(e for e in range(6) if squared_numerator <= checked(e * e * squared_denominator))
    assert direct_bound == 0 or squared_error > (direct_bound - 1) ** 2

    # Original N=1 integer residual scaling, independent of the remainder test.
    residuals = []
    for i in range(d):
        residual = checked(-Q * a[i] * b)
        for j in range(d):
            residual = checked(residual + checked(a[i] * a[j] * words[j]))
        residuals.append(checked(residual + checked(p * Q * (words[i] - prior[i]))))
    residual_l1 = checked_sum(abs(r) for r in residuals)
    old_bound = residual_l1 // (p * Q) + int(residual_l1 % (p * Q) != 0)
    assert squared_error <= F(residual_l1, p * Q) ** 2 <= old_bound ** 2
    assert direct_bound <= old_bound
    exact_out = [i for i, v in enumerate(exact_words) if abs(v) > LIMIT]
    rounded_out = [i for i, v in enumerate(words) if abs(v) > LIMIT]
    inputs = {"features_q24": features, "prior_q24": prior, "target_q24": b, "lambda_q24": p}
    row = [case_id, d, str(squared_error.numerator), str(squared_error.denominator), direct_bound,
           old_bound, len(exact_out), len(rounded_out), largest_bits,
           hashlib.sha256(json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()]
    witness = {"case_id": case_id, "inputs": inputs, "D": str(denominator), "C": str(correction),
               "exact_outside_head_indices": exact_out, "rounded_outside_head_indices": rounded_out,
               "rounded_words": words, "residual_l1": str(residual_l1), "direct_bound": direct_bound,
               "original_residual_bound": old_bound}
    return row, witness


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("verify_single_row_ridge_result.json"))
    parser.add_argument("--proof", type=Path, default=Path(__file__).with_name("single_row_ridge_closed_form_zh.md"))
    args = parser.parse_args()
    rows, outside = [], []
    maxima = {}
    for fixture in fixtures():
        row, witness = review(*fixture)
        rows.append(row)
        if row[6] or row[7]:
            outside.append(witness)
        for name, value in (("direct_raw_l2_bound", row[4]), ("original_residual_raw_l2_bound", row[5]),
                            ("checked_i128_magnitude_bits", row[8])):
            if name not in maxima or value > maxima[name]["value"]:
                maxima[name] = {"value": value, "witness": witness}
    assert len(rows) == 3645 + 24
    ties = []
    for n in (-5, -3, -1, 1, 3):
        actual, expected = round_even(n, 2), round(F(n, 2))
        assert actual == expected
        ties.append({"numerator": n, "denominator": 2, "integer_rule": actual, "Fraction_round": expected})
    dmax, cmax = 4105 * Q * Q, 4112 * Q * Q
    bounds = {"sum_a_squared": 4097 * Q * Q, "sum_abs_a_prior": 4104 * Q * Q,
              "D": dmax, "abs_C": cmax, "abs_N_i": 65736 * Q ** 3,
              "rounded_abs_word_coarse": 32904 * Q + 1, "twice_remainder_strict_upper": 2 * dmax,
              "sum_rounding_remainder_squared": 65 * dmax * dmax // 4,
              "E5_squared_times_D_squared": 25 * dmax * dmax}
    assert bounds["rounded_abs_word_coarse"] < 1 << 40
    assert all(0 <= value <= I128_MAX for value in bounds.values())
    report = {
        "status": "all_exact_checks_passed", "baseline_commit": BASE_COMMIT,
        "method": "Deterministic exact Fraction identities; no Rust, no training source import, no RNG, no timing or speed claim.",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "proof_sha256_at_review": hashlib.sha256(args.proof.read_bytes()).hexdigest(),
        "fixture_protocol": {"grid_features": [-Q, 0, Q], "grid_feature_width": 2,
            "grid_priors": [-Q, 0, Q], "grid_targets": [-LIMIT, -1, 0, 1, LIMIT], "grid_lambdas": [1, Q, LIMIT],
            "boundary_feature_width": 64, "boundary_feature_patterns": ["all +8Q", "all -8Q", "alternating +8Q,-8Q"],
            "boundary_prior_patterns": ["all -8Q", "all +8Q"], "boundary_targets": [-LIMIT, LIMIT], "boundary_lambdas": [1, LIMIT],
            "bias_feature_q24": Q, "grid_cases": 3645, "boundary_cases": 24, "standalone_signed_half_ties": 5},
        "summary": {"input_domain_valid_cases": len(rows), "failed_checks": 0,
            "full_matrix_entries": sum(r[1] ** 2 for r in rows), "zero_normal_equation_rows": sum(r[1] for r in rows),
            "exact_outside_head_cases": sum(r[6] > 0 for r in rows), "rounded_outside_head_cases": sum(r[7] > 0 for r in rows),
            "direct_bound_strictly_below_original_residual_bound_cases": sum(r[4] < r[5] for r in rows)},
        "analytic_i128_bounds": {name: {"decimal": str(value), "magnitude_bits": value.bit_length()} for name, value in bounds.items()},
        "maxima": maxima, "all_outside_head_witnesses": outside, "signed_half_ties": ties,
        "case_columns": ["case_id", "dimension", "exact_raw_l2_error_squared_numerator", "denominator",
            "direct_raw_l2_integer_bound", "original_residual_raw_l2_integer_bound", "exact_outside_head_count",
            "rounded_outside_head_count", "largest_checked_i128_magnitude_bits", "canonical_input_sha256"],
        "cases": rows,
        "limits": ["Finite cases verify implementation details; analytic argument covers the stated domain.",
            "Out-of-head-range unconstrained candidates must be rejected, not clipped.",
            "Original residual diagnostic is evaluated on the exact rounded proposal, not an observed Rust Cholesky result.",
            "No authority, adoption, generalization, encoder, or global NDU claim is implied."]}
    data = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    temporary = args.output.with_name(args.output.name + ".tmp")
    with temporary.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, args.output)
    print(json.dumps({"output": str(args.output), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                      "summary": report["summary"], "maxima": {k: v["value"] for k, v in maxima.items()}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
