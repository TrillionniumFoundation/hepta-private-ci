"""Exact-rational structure bounds for a frozen approximate coefficient field.

This does not certify approximation error to the financial function or floating
point execution. Every coefficient and domain constant is an exact binary64
rational; floating conversions below are explicitly display-only.
"""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import time


HERE = Path(__file__).resolve().parent
TABLE_SHA256 = "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"
INTERPRETER_SHA256 = "807a07ecba6341ea4f05884ead447e5e44b7fa2ce6f5d3aa3c1ec502f3c7e903"


def exact_binary64(value):
    if not isinstance(value, float):
        raise TypeError("Expected a JSON-decoded binary64 value")
    return Fraction.from_float(value)


def witness(value):
    return {
        "numerator": str(value.numerator),
        "denominator": str(value.denominator),
        "approximate_display_only": float(value),
    }


def power_to_bernstein(coefficients):
    """Exact coefficients on [0,1], retaining the supplied power degree."""
    from math import comb

    n = len(coefficients) - 1
    return [
        sum((coefficients[k] * Fraction(comb(i, k), comb(n, k))
             for k in range(i + 1)), Fraction(0))
        for i in range(n + 1)
    ]


def certify_structure(coefficients, ell_lo, ell_hi, mid, half, x_lo, x_hi, scale):
    if len(coefficients) != 7 or any(len(row) != 64 for row in coefficients):
        raise ValueError("Expected seven Chebyshev rows and 64 output columns")
    c = [[exact_binary64(v) for v in row] for row in coefficients]
    lo, hi, mu, width, xmin, xmax, length = map(
        exact_binary64, (ell_lo, ell_hi, mid, half, x_lo, x_hi, scale))
    if not (lo < hi and width > 0 and length > 0 and xmin < 0 < xmax):
        raise ValueError("Invalid admitted domain or normalization")
    tmin, tmax, umax = (lo - mu) / width, (hi - mu) / width, xmax / length
    if not (-1 <= tmin <= tmax <= 1 and umax <= 1):
        raise ValueError("These bounds require actual t in [-1,1] and u in [0,1]")

    rho_variation = sum((abs(c[j][1]) for j in range(1, 7)), Fraction(0))
    rho_lower, rho_upper = c[0][1] - rho_variation, c[0][1] + rho_variation
    b_variation = sum((abs(c[j][0]) for j in range(1, 7)), Fraction(0))
    b_derivative_variation = sum(
        (j * j * abs(c[j][0]) for j in range(2, 7)), Fraction(0))
    b_derivative_lower = (c[1][0] - b_derivative_variation) / width
    b_derivative_upper = (c[1][0] + b_derivative_variation) / width
    rho_derivative_variation = sum(
        (j * j * abs(c[j][1]) for j in range(2, 7)), Fraction(0))

    p_mean = c[0][2:33]
    p_variation = sum((abs(c[j][2 + k]) for j in range(1, 7)
                       for k in range(31)), Fraction(0))
    p_coarse_lower = p_mean[0] + sum((min(v, 0) for v in p_mean[1:]),
                                    Fraction(0)) - p_variation
    p_coarse_upper = p_mean[0] + sum((max(v, 0) for v in p_mean[1:]),
                                    Fraction(0)) + p_variation
    p_bernstein = power_to_bernstein(p_mean)
    p_bernstein_lower = min(p_bernstein) - p_variation
    p_bernstein_upper = max(p_bernstein) + p_variation
    p_lower = max(p_coarse_lower, p_bernstein_lower)
    p_upper = min(p_coarse_upper, p_bernstein_upper)
    checks = {
        "actual_normalized_domain_supported": True,
        "rho_strictly_between_zero_and_one": 0 < rho_lower <= rho_upper < 1,
        "b_strictly_increasing_in_liquidity": b_derivative_lower > 0,
        "P_strictly_positive_on_positive_rectangle": p_lower > 0,
        "A_nonnegative_on_admitted_domain": p_lower >= 0,
    }
    return {
        "checks": checks,
        "all_sufficient_conditions_pass": all(checks.values()),
        "actual_domain": {
            "t_min": witness(tmin), "t_max": witness(tmax),
            "u_min": witness(Fraction(0)), "u_max": witness(umax),
            "x_min": witness(xmin), "x_max": witness(xmax),
        },
        "bounds": {
            "rho_lower": witness(rho_lower), "rho_upper": witness(rho_upper),
            "b_lower": witness(c[0][0] - b_variation),
            "b_upper": witness(c[0][0] + b_variation),
            "b_ell_lower": witness(b_derivative_lower),
            "b_ell_upper": witness(b_derivative_upper),
            "rho_ell_lower": witness((c[1][1] - rho_derivative_variation) / width),
            "rho_ell_upper": witness((c[1][1] + rho_derivative_variation) / width),
            "P_chebyshev_power_lower": witness(p_coarse_lower),
            "P_chebyshev_power_upper": witness(p_coarse_upper),
            "P_bernstein_mean_minus_variation_lower": witness(p_bernstein_lower),
            "P_bernstein_mean_plus_variation_upper": witness(p_bernstein_upper),
            "P_lower": witness(p_lower), "P_upper": witness(p_upper),
            "A_lower": witness(min(Fraction(0), xmax * xmax * p_lower)),
            "A_upper": witness(max(Fraction(0), xmax * xmax * p_upper)),
        },
        "proof_scope": {
            "exact_operator_defined_by_stored_binary64_coefficients": True,
            "uniform_true_financial_approximation_error": False,
            "floating_point_execution_error": False,
            "trajectory_or_cycle_certificate": False,
            "GPU_execution_or_speed_claim": False,
        },
        "inconclusive_is_not_a_counterexample": True,
    }


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain earlier certificates")
    start = time.perf_counter()
    table = HERE / "liquidity_field_table_v1.json"
    interpreter = HERE / "liquidity_field.py"
    contract = HERE / "CHEBYSHEV_OPERATOR_CONTRACT_ZH.md"
    if sha256(table) != TABLE_SHA256 or sha256(interpreter) != INTERPRETER_SHA256:
        raise ValueError("frozen table/interpreter identity mismatch")
    doc = json.loads(table.read_text())
    expected_columns = {"b": [0, 1], "rho": [1, 2], "P": [2, 33], "Q": [33, 64]}
    if not (doc["schema"] == "hcsn-liquidity-field-table-v1"
            and doc["coefficient_shape"] == [7, 64]
            and doc["columns"] == expected_columns
            and doc["liquidity_degree"] == 6 and doc["state_degree"] == 32
            and doc["variable_physical_coordinate"] == 6
            and doc["basis_order"] == "T_0(t) through T_6(t), coefficients ascending"):
        raise ValueError("table interpretation mismatch")
    for value, encoded in zip(doc["liquidity_bounds"], doc["liquidity_bounds_hex"]):
        if value.hex() != encoded:
            raise ValueError("domain hexadecimal identity mismatch")
    for key in ("liquidity_mid", "liquidity_half", "state_scale"):
        if doc[key].hex() != doc[key + "_hex"]:
            raise ValueError("normalization hexadecimal identity mismatch")
    # Degree elevation of 1-u+u^2 provides a small exact arithmetic sanity check.
    elevated = power_to_bernstein([Fraction(1), Fraction(-1), Fraction(1)]
                                  + [Fraction(0)] * 28)
    expected = [1 - Fraction(i, 30) + Fraction(i * (i - 1), 30 * 29)
                for i in range(31)]
    if elevated != expected:
        raise ArithmeticError("independent Bernstein degree-elevation identity")
    lo, hi = doc["liquidity_bounds"]
    xmin, xmax = map(float, doc["margin_bounds"])
    report = certify_structure(doc["chebyshev_coefficients"], lo, hi,
                               doc["liquidity_mid"], doc["liquidity_half"],
                               xmin, xmax, doc["state_scale"])
    report.update({
        "schema": "hcsn-chebyshev-exact-structure-certificate-v1",
        "status": "pass" if report["all_sufficient_conditions_pass"] else "inconclusive",
        "source_sha256": {p.name: sha256(p) for p in
                          (table, interpreter, contract, Path(__file__))},
        "fixed_center_binary64_hex": [v.hex() for v in doc["fixed_center_binary64"]],
        "symbolic_contact": {
            "interpretation": "A=x_positive^2*P; R_positive=1-rho-rho*x+x^2*Q; R_negative=1-rho*exp(x)",
            "shared_rho_in_frozen_source_read_only_review": True,
            "joint_C1_in_exact_arithmetic": True,
            "C2_claim": False,
        },
        "arithmetic": {
            "bounds": "Python arbitrary-precision integers and Fraction only",
            "transcendental_calls_in_bounds": 0,
            "Bernstein_exact_degree_elevation_identity": True,
            "float_approximate_display_values_are_not_proof_endpoints": True,
            "trusted_base": "Python JSON binary64 decoding, integers, Fraction and standard combinatorial identities; not a proof-assistant formalization",
        },
        "runtime": {"python": platform.python_version(),
                    "seconds": time.perf_counter() - start},
    })
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": report["status"], "checks": report["checks"],
                      "bounds_display_only": {k: v["approximate_display_only"]
                                              for k, v in report["bounds"].items()}}))
    if report["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
