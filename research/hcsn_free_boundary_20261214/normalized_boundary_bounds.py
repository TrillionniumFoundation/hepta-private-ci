"""Exact coefficient bounds for a frozen approximate boundary response.

No financial approximation or finite-precision execution bound is asserted.
"""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform


HERE = Path(__file__).resolve().parent
TABLE_SHA256 = "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"


def record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_display_only": float(value)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain previous evidence")
    table = HERE / "liquidity_field_table_v1.json"
    digest = hashlib.sha256(table.read_bytes()).hexdigest()
    if digest != TABLE_SHA256:
        raise ValueError("frozen table identity mismatch")
    doc = json.loads(table.read_text())
    q = Fraction.from_float
    lo, hi = map(q, doc["liquidity_bounds"])
    mid, half = q(doc["liquidity_mid"]), q(doc["liquidity_half"])
    ell0 = q(doc["fixed_center_binary64"][6])
    coefficients = [q(row[0]) for row in doc["chebyshev_coefficients"]]
    if not (len(coefficients) == 7 and ell0 == mid and half > 0
            and -1 <= (lo - mid) / half < (hi - mid) / half <= 1):
        raise ValueError("this certificate requires the frozen centered axis")
    first_variation = sum((j*j*abs(coefficients[j]) for j in range(2, 7)), Fraction(0))
    first_lower = (coefficients[1] - first_variation) / half
    first_upper = (coefficients[1] + first_variation) / half
    second_upper = sum((Fraction(j*j*(j*j-1), 3)*abs(coefficients[j])
                        for j in range(2, 7)), Fraction(0)) / (half*half)
    center_first = (coefficients[1]-3*coefficients[3]+5*coefficients[5])/half
    center_second = (4*coefficients[2]-16*coefficients[4]+36*coefficients[6])/(half*half)
    amplitude = q(.0004)
    amplitude_slack = min(mid-lo, hi-mid)
    checks = {
        "normalized_domain_within_minus_one_one": True,
        "strict_monotone_approximate_boundary": first_lower > 0,
        "nonzero_reference_amplitude_inside_full_axis": 0 < amplitude < amplitude_slack,
        "center_derivative_inside_certified_interval": first_lower <= center_first <= first_upper,
        "center_second_derivative_inside_certified_bound": abs(center_second) <= second_upper,
    }
    report = {
        "schema": "hcsn-normalized-boundary-response-exact-bounds-v1",
        "status": "pass" if all(checks.values()) else "fail",
        "checks": checks,
        "sources": {table.name: digest,
                    Path(__file__).name: hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "bounds": {
            "beta_ell_lower": record(first_lower),
            "beta_ell_upper": record(first_upper),
            "abs_beta_ell_ell_upper": record(second_upper),
            "center_beta_ell": record(center_first),
            "center_beta_ell_ell": record(center_second),
            "amplitude": record(amplitude),
            "uniform_all_z_admissible_amplitude": record(amplitude_slack),
            "absolute_response_minus_scaled_tanh_upper": record(amplitude*second_upper/2),
            "relative_response_minus_scaled_tanh_upper": record(amplitude*second_upper/(2*center_first)),
            "abs_M_amplitude_derivative_upper": record(second_upper/2),
        },
        "identities": {
            "M": "tanh(z)*integral_0^1 beta_ell(ell0+s*e*tanh(z)) ds",
            "M_z": "beta_ell(ell0+e*tanh(z))*sech(z)^2",
            "M_e": "tanh(z)^2*integral_0^1 s*beta_ell_ell(ell0+s*e*tanh(z)) ds",
            "general_error_bound": "abs(M-beta_ell(ell0)*tanh(z)) <= abs(e)*sup_abs_beta_ell_ell*tanh(z)^2/2",
        },
        "scope": {
            "exact_real_function_defined_by_frozen_binary64_table": True,
            "uniform_true_financial_function_error": False,
            "floating_point_runtime_or_observation_noise_bound": False,
            "trajectory_stability_or_network_performance": False,
            "physical_boundary_contains_information_at_zero_amplitude": False,
        },
        "arithmetic": "Python integers/Fraction; float conversions are display only",
        "python": platform.python_version(),
    }
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": report["status"], "checks": checks,
                      "bounds_display_only": {k: v["approximate_display_only"]
                                              for k, v in report["bounds"].items()}}))
    if report["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
