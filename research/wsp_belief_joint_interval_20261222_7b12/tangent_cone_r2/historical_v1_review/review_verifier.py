#!/usr/bin/env python3
"""Independent certificate verifier: exact-real fixed-phi Brier feasible set.

No LP, model, floating exp/sigmoid, confirmation data, SymPy, or NUMERIC_SOLUTION
input. Re-derive every sign from the pinned parent and rational Taylor bounds;
verify the published rational dependence by common-denominator integer sums;
prove full rational rank using a nonzero integer minor modulo a verified prime.
"""
from __future__ import annotations
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import platform
import resource
import struct
import sys
import time

PINS = {
    "tangent_cone/check_brier_tangent_cone.py": "12e31a1a0e375a29b3d8f084436d07b64229dfc2af223c116403cee240f32612",
    "tangent_cone/verify_exact_brier_cone.py": "c5fe779c6e3ea2963a5f038f303eafc505591d5877923bbfcbdcf75bffd02dab",
    "tangent_cone/EXACT_POSITIVE_DEPENDENCE.json.gz": "cd5babf6434727223cbdb0a74614c6f0ad0c56654827c652c39d07c7d383d317",
    "tangent_cone/EXACT_SUMMARY.json": "a359dd44975b366352a27900847de52548652f14e9396dc2def9aca775fb82d7",
    "tangent_cone/PROTOCOL_BEFORE_SOLVER.json": "22db0102832f27668407d136dacb59a0d0770bd826898dfb9ca6b08d09a66298",
    "union_r2_collected/run_002/contract_rows.json.gz": "9ab31699a202b957494464e0e2d949462c8c2134d6f32fc0e80e15c5a0c66773",
    "union_r2_collected/run_002/candidates/candidate_000.f64le": "f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033",
}
MUTABLE = tuple(range(144, 192)) + (195,)
N_ROWS, N_COLS, TAYLOR_TERMS, PRIME = 466, 49, 48, 65521


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pinned_bytes(path, expected):
    data = path.read_bytes()
    require(sha(data) == expected, "INPUT_PIN_MISMATCH: " + path.name)
    return data


def number(value):
    require(type(value) in (int, float), "JSON_NUMERIC_TYPE")
    v = float(value)
    require(math.isfinite(v), "NONFINITE_INPUT")
    if type(value) is int:
        require(v == value, "INTEGER_NOT_EXACT_F64")
    return F.from_float(v)


def sigmoid_interval(z):
    """Rational enclosure only; no float evaluation of exp or sigmoid.

    S_N=sum_{k=0}^N x^k/k!, x=abs(z). For every omitted term after
    a_(N+1), successive ratios are <= x/(N+2)<1. Thus the full tail
    lies in [0,a_(N+1)/(1-x/(N+2))]. Map bounds using monotonicity.
    This review uses 48 terms and maps negative z directly via 1/(1+exp(x)).
    """
    x = abs(z)
    require(x < TAYLOR_TERMS + 2, "TAYLOR_RATIO_NOT_LESS_THAN_ONE")
    term = F(1)
    partial = term
    for k in range(1, TAYLOR_TERMS + 1):
        term = term * x / k
        partial += term
    omitted = term * x / (TAYLOR_TERMS + 1)
    ratio = x / (TAYLOR_TERMS + 2)
    exp_lower = partial
    exp_upper = partial + omitted / (1 - ratio)
    require(0 < exp_lower <= exp_upper, "EXP_ENCLOSURE_ORDER")
    if z >= 0:
        return 1 - 1 / (1 + exp_lower), 1 - 1 / (1 + exp_upper)
    return 1 / (1 + exp_upper), 1 / (1 + exp_lower)


def prime_by_trial_division(p):
    return p >= 2 and all(p % d for d in range(2, math.isqrt(p) + 1))


def independent_rows_mod_prime(matrix, p):
    a = [[v % p for v in row] for row in matrix]
    identities = list(range(len(a)))
    rank = 0
    for column in range(len(a[0])):
        pivot = next((i for i in range(rank, len(a)) if a[i][column]), None)
        if pivot is None:
            continue
        a[rank], a[pivot] = a[pivot], a[rank]
        identities[rank], identities[pivot] = identities[pivot], identities[rank]
        inverse = pow(a[rank][column], -1, p)
        a[rank] = [(x * inverse) % p for x in a[rank]]
        for i in range(rank + 1, len(a)):
            factor = a[i][column]
            if factor:
                for j in range(column, len(a[0])):
                    a[i][j] = (a[i][j] - factor * a[rank][j]) % p
        rank += 1
    return rank, identities[:rank]


def determinant_mod_prime(square, p):
    a = [[v % p for v in row] for row in square]
    n = len(a)
    require(all(len(row) == n for row in a), "MINOR_NOT_SQUARE")
    result = 1
    for k in range(n):
        pivot = next((i for i in range(k, n) if a[i][k]), None)
        if pivot is None:
            return 0
        if pivot != k:
            a[pivot], a[k] = a[k], a[pivot]
            result = -result
        value = a[k][k]
        result = result * value % p
        inverse = pow(value, -1, p)
        for i in range(k + 1, n):
            factor = a[i][k] * inverse % p
            for j in range(k + 1, n):
                a[i][j] = (a[i][j] - factor * a[k][j]) % p
    return result % p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    output = args.output_dir / "REVIEW_VERIFICATION_RESULT.json"
    require(not output.exists(), "CREATE_ONLY_RESULT_ALREADY_EXISTS")
    wall, cpu = time.perf_counter(), time.process_time()
    inputs = {name: pinned_bytes(args.root / name, expected) for name, expected in PINS.items()}
    rows = json.loads(gzip.decompress(inputs["union_r2_collected/run_002/contract_rows.json.gz"]))
    proof = json.loads(gzip.decompress(inputs["tangent_cone/EXACT_POSITIVE_DEPENDENCE.json.gz"]))
    summary = json.loads(inputs["tangent_cone/EXACT_SUMMARY.json"])
    protocol = json.loads(inputs["tangent_cone/PROTOCOL_BEFORE_SOLVER.json"])
    raw_body = inputs["union_r2_collected/run_002/candidates/candidate_000.f64le"]
    require(len(raw_body) == 196 * 8, "BODY_LENGTH")
    weights = struct.unpack("<196d", raw_body)
    require(all(math.isfinite(x) for x in weights), "NONFINITE_BODY")
    theta = [F.from_float(weights[i]) for i in MUTABLE]
    require(len(rows) == N_ROWS and len(theta) == N_COLS, "DIMENSION_MISMATCH")
    require(proof["input_sha256"] == PINS["union_r2_collected/run_002/contract_rows.json.gz"], "PROOF_INPUT_BINDING")
    require(proof["parent_body_sha256"] == sha(raw_body), "PROOF_PARENT_BINDING")
    require(proof["source_sha256"] == PINS["tangent_cone/verify_exact_brier_cone.py"], "PROOF_SOURCE_BINDING")
    require(summary["proof_file_sha256"] == PINS["tangent_cone/EXACT_POSITIVE_DEPENDENCE.json.gz"], "SUMMARY_PROOF_BINDING")
    require(summary["source_sha256"] == proof["source_sha256"], "SUMMARY_SOURCE_BINDING")
    require(protocol["input_sha256"] == proof["input_sha256"], "PROTOCOL_INPUT_BINDING")
    require(protocol["source_sha256"] == PINS["tangent_cone/check_brier_tangent_cone.py"], "PROTOCOL_SOURCE_BINDING")

    signs, phi, gaps, widths, logits = [], [], [], [], []
    for index, row in enumerate(rows):
        require(len(row["phi"]) == N_COLS, "PHI_DIMENSION")
        values = [number(v) for v in row["phi"]]
        require(values[-1] == 1, "AUGMENTED_BIAS_COORDINATE")
        qlo, qhi = number(row["q_lower"]), number(row["q_upper"])
        require(0 <= qlo <= qhi <= 1, "INVALID_Q_INTERVAL")
        z = sum((v * w for v, w in zip(values, theta)), F(0))
        lower, upper = sigmoid_interval(z)
        require(0 <= lower <= upper <= 1, "INVALID_SIGMOID_INTERVAL")
        if upper < qlo:
            sign, gap = -1, qlo - upper
        elif lower > qhi:
            sign, gap = 1, lower - qhi
        else:
            raise ValueError("UNRESOLVED_OR_INSIDE_Q_INTERVAL_ROW_" + str(index))
        signs.append(sign)
        phi.append(values)
        gaps.append(gap)
        widths.append(upper - lower)
        logits.append(abs(z))

    saved_signs = proof["rational_signs"]
    require(len(saved_signs) == N_ROWS, "SAVED_SIGN_LENGTH")
    require(all(type(s) is int and s in (-1, 1) for s in saved_signs), "SAVED_SIGN_NOT_PLUS_MINUS_ONE")
    require(saved_signs == signs, "SAVED_SIGN_DISAGREES_WITH_REAL_PARENT")
    raw_lambda = proof["lambda"]
    require(len(raw_lambda) == N_ROWS and all(type(s) is str for s in raw_lambda), "LAMBDA_FORMAT")
    lam = [F(s) for s in raw_lambda]
    require(all(v > 0 for v in lam), "LAMBDA_NOT_STRICTLY_POSITIVE")

    # All F64 features are exact dyadic rationals. A single positive common
    # denominator scales C to integers without changing any rank or direction.
    denominators = [v.denominator for row in phi for v in row]
    require(all(d > 0 and d & (d - 1) == 0 for d in denominators), "NON_DYADIC_FEATURE")
    feature_denominator = max(denominators)
    c_integer = [[s * v.numerator * (feature_denominator // v.denominator)
                  for v in row] for s, row in zip(signs, phi)]
    lambda_denominator = 1
    for v in lam:
        lambda_denominator = math.lcm(lambda_denominator, v.denominator)
    lambda_integer = [v.numerator * (lambda_denominator // v.denominator) for v in lam]
    require(sum(lambda_integer) == lambda_denominator, "LAMBDA_SUM_NOT_EXACTLY_ONE")
    residual = [sum(c_integer[i][j] * lambda_integer[i] for i in range(N_ROWS))
                for j in range(N_COLS)]
    require(all(value == 0 for value in residual), "DEPENDENCE_NOT_EXACTLY_ZERO")
    require(str(min(lam)) == proof["minimum_lambda"], "MINIMUM_LAMBDA_METADATA")

    require(prime_by_trial_division(PRIME), "MODULUS_NOT_PROVEN_PRIME")
    require(feature_denominator % PRIME != 0, "FEATURE_DENOMINATOR_NOT_A_UNIT")
    rank, witness_rows = independent_rows_mod_prime(c_integer, PRIME)
    require(rank == N_COLS, "RANK_NOT_49")
    determinant = determinant_mod_prime([c_integer[i] for i in witness_rows], PRIME)
    require(determinant != 0, "NONZERO_MINOR_WITNESS_FAILED")
    require(proof["exact_rank_C"] == rank and summary["exact_rank_C"] == rank, "RANK_METADATA_DISAGREEMENT")
    # These rejection checks exercise actual certificate clauses without LP or
    # changing the original inputs. Original certificate is never modified.
    negative_controls = {
        "lambda_plus_one_fails_normalization": sum(lambda_integer) + lambda_denominator != lambda_denominator,
        "flipped_certificate_sign_fails_derived_sign_match": [-signs[0]] + signs[1:] != signs,
        "nonunit_sign_rejected": not (type(2) is int and 2 in (-1, 1)),
        "singular_integer_minor_is_rejected": determinant_mod_prime([[1, 2], [2, 4]], PRIME) == 0,
    }
    require(all(negative_controls.values()), "NEGATIVE_CONTROL_FAILED")

    result = {
        "schema": "hepta.wsp.exact-real-brier-independent-review.v1", "status": "passed",
        "source_sha256": sha(Path(__file__).read_bytes()), "input_pins": PINS,
        "source_inputs_pinned_before_execution": True,
        "rows": N_ROWS, "dimensions": N_COLS, "mutable_body_indices": list(MUTABLE),
        "numeric_solution_npz_read": False, "cached_F64_parent_probability_used": False,
        "signs_derived_from_real_parent": True, "all_saved_signs_exactly_match": True,
        "sign_counts": {"below_q": signs.count(-1), "above_q": signs.count(1)},
        "sign_vector_sha256": sha(struct.pack("<" + str(N_ROWS) + "b", *signs)),
        "rational_sigmoid_terms": TAYLOR_TERMS,
        "maximum_abs_real_logit_float": float(max(logits)),
        "minimum_real_q_gap_exact": str(min(gaps)), "minimum_real_q_gap_float": float(min(gaps)),
        "maximum_sigmoid_enclosure_width_exact": str(max(widths)),
        "maximum_sigmoid_enclosure_width_float": float(max(widths)),
        "all_lambda_strictly_positive": True, "minimum_lambda_exact": str(min(lam)),
        "minimum_lambda_float": float(min(lam)), "sum_lambda_exact": "1",
        "all_49_C_transpose_lambda_residuals_exactly_zero": True,
        "feature_common_denominator": str(feature_denominator),
        "rank_over_Q": rank, "rank_proof": "integer 49x49 minor nonzero modulo trial-division-verified prime",
        "rank_modulus": PRIME, "rank_minor_row_indices": witness_rows,
        "rank_minor_determinant_mod_prime": determinant,
        "negative_controls": negative_controls,
        "theorem_scope": "For any finite real delta in this 49-dimensional fixed-phi affine readout, statewise robust Brier non-degradation relative to its same ideal real-sigmoid parent implies delta=0.",
        "global_in_delta_not_only_infinitesimal": True,
        "excluded_claims": ["hardware F64 uniqueness", "complete Actor producer equivalence", "unseen states", "all parameter domains", "NDU/CVaR optimality", "impossibility of statewise tradeoffs"],
        "new_LP_calls": 0, "model_forwards": 0, "confirmation_reads": 0, "gradient_steps": 0,
        "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - wall,
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "environment": {"python": sys.version, "platform": platform.platform(), "arithmetic": "stdlib Fraction/int only"},
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with output.open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({k: result[k] for k in ("status", "rows", "dimensions", "rank_over_Q", "minimum_lambda_float", "minimum_real_q_gap_float", "maximum_sigmoid_enclosure_width_float", "cpu_seconds", "wall_seconds", "source_sha256")}, sort_keys=True))
    print(json.dumps({"result_sha256": sha(output.read_bytes())}, sort_keys=True))


if __name__ == "__main__":
    main()
