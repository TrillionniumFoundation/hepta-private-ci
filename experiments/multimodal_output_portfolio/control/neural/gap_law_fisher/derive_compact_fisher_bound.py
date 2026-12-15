"""Exact rational constants for the fixed-gap compact Fisher envelope.

No density, score, quadrature, sampler, encoder, decoder or optimizer is executed.
The accompanying derivation establishes the mathematical envelope. Exact ratios
are the certificates; floating displays are for reading only.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from math import isqrt
from pathlib import Path
import time

SPEC = {
    "b_min": F(4, 5), "b_max": F(1), "initial_gap_min": F(1, 2),
    "voltage_abs_max": F(3, 10), "drift_abs_max": F(1),
    "sigma_min": F(3, 5), "sigma_max": F(4, 5),
    "t_min": F(7, 10), "t_max": F(9, 10),
    "brownian_amplitude_upper": F(4, 5),
}
MOMENTS = [F(1), F(8, 5), F(2), F(16, 5), F(6)]


def record(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator),
            "float_display_only": float(x)}


def square_moment(polynomial):
    # All coefficients are nonnegative, so replacing moments by upper bounds is valid.
    if any(x < 0 for x in polynomial):
        raise ValueError("Negative envelope coefficient")
    coefficients = [F(0)] * 5
    for i, x in enumerate(polynomial):
        for j, y in enumerate(polynomial):
            coefficients[i + j] += x * y
    value = sum(x * m for x, m in zip(coefficients, MOMENTS))
    return coefficients, value


def rational_sqrt_upper(x, places=12):
    scale = 10 ** places
    floor_scaled_square = x.numerator * scale * scale // x.denominator
    upper = F(isqrt(floor_scaled_square) + 1, scale)
    if upper * upper < x:
        raise ArithmeticError("Rational root enclosure failed")
    return upper


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    p = SPEC
    b0, b1, d0 = p["b_min"], p["b_max"], p["initial_gap_min"]
    V, M = p["voltage_abs_max"], p["drift_abs_max"]
    s, S, lo, T = p["sigma_min"], p["sigma_max"], p["t_min"], p["t_max"]
    A = p["brownian_amplitude_upper"]
    if not (0 < b0 <= b1 and 0 < d0 and 0 <= V and 0 <= M
            and 0 < s <= S and 0 < lo <= T and A > 0 and A * A >= S * S * T):
        raise ValueError("Invalid compact or Brownian amplitude bound")
    # Integral lower sum: pi > 4*sum_{k=0}^{63}(-1)^k/(2*k+1) > 25/8.
    pi_lower = 4 * sum((F(1, 2 * k + 1) if k % 2 == 0 else -F(1, 2 * k + 1)) for k in range(64))
    if not pi_lower > F(25, 8):
        raise ArithmeticError("Rational Gaussian-moment certificate failed")
    q0 = s * s * lo
    D = V + M * T
    kb = max(1 / min(b0, d0), 2 / b0)
    polynomial = {
        "v": [4 * D / q0 + 1 / d0, 5 * A / q0, F(0)],
        "sigma": [3 / s + 8 * D * (D + V) / (q0 * s),
                  8 * A * (2 * D + V) / (q0 * s), 9 * A * A / (q0 * s)],
        "b": [4 * D * D / (b0 * q0) + 2 * (D + V) / q0 + kb,
              3 * A / q0 + 9 * D * A / (b0 * q0), 5 * A * A / (b0 * q0)],
        "t": [F(3, 2) / lo + 4 * D * (D + V) / (q0 * lo),
              M * A / q0 + 4 * A * (2 * D + V) / (q0 * lo),
              F(9, 2) * A * A / (q0 * lo)],
    }
    rows = {}
    for name, poly in polynomial.items():
        squared, value = square_moment(poly)
        rows[name] = {"score_envelope_coefficients": [record(x) for x in poly],
                      "squared_polynomial_coefficients": [record(x) for x in squared],
                      "second_moment_upper": record(value)}
    exact_drift_upper = T / (s * s)
    bound = exact_drift_upper + sum(square_moment(poly)[1] for poly in polynomial.values())
    quantum = F(1, 2 ** 24)
    parameter_norm_squared_upper = 5 * quantum * quantum / 4
    tv_squared_upper = bound * parameter_norm_squared_upper / 4
    root_upper = rational_sqrt_upper(tv_squared_upper)
    tv_upper = min(F(1), root_upper)
    result = {
        "schema": "hepta-fixed-gap-compact-fisher-rational-envelope-v1",
        "complete": True,
        "analysis_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "exact algebra for a stated compact; no learned encoder or quality evaluation",
        "physical_order": ["v", "mu", "sigma", "b", "t"],
        "compact_bounds": {k: record(v) for k, v in p.items()},
        "normalization": "B=sup_{0<=r<=1}|W_r|; A^2 >= sigma_max^2*t_max",
        "A_squared_condition_passed": A * A >= S * S * T,
        "variance_min": record(q0), "D": record(D), "barrier_log_image_bound": record(kb),
        "brownian_moment_upper_order_0_to_4": [record(x) for x in MOMENTS],
        "pi_integral_lower_certificate": record(pi_lower),
        "pi_lower_exceeds_25_over_8": pi_lower > F(25, 8),
        "polynomial_rows": rows,
        "drift_fisher_uniform_upper": record(exact_drift_upper),
        "uniform_fisher_spectral_upper": record(bound),
        "certificate_scope": "real-valued fixed-gap law on the entire stated K; no floating implementation error enclosure",
        "conditional_q24_example": {
            "condition": "both five-coordinate physical parameter vectors and their segment are in K; each coordinate error is at most 2^-25",
            "not_assumed": "feature-space Q24 rounding alone does not establish this physical-coordinate error condition",
            "q24_quantum": record(quantum),
            "parameter_norm_squared_upper": record(parameter_norm_squared_upper),
            "tv_squared_upper_before_cap": record(tv_squared_upper),
            "sqrt_rational_upper_before_cap": record(root_upper),
            "tv_upper_after_cap": record(tv_upper),
            "rational_square_check_passed": root_upper * root_upper >= tv_squared_upper,
            "payoff_condition": "barrier, decoder or context changes require a separate epsilon reward bound",
        },
        "ledger": {"new_random_draws": 0, "reused_draws": 0, "density_calls": 0,
                   "score_calls": 0, "quadrature_points": 0, "model_forward_calls": 0, "training_updates": 0},
        "runtime_float_roundoff_enclosure": False,
        "exact_arithmetic_scope": "rational constants and root upper bound; displayed floats are not certificates",
        "elapsed_seconds_before_output_write": time.perf_counter() - started,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": True, "fisher_spectral_upper_display": float(bound),
                      "tv_upper_rational": str(tv_upper), "tv_upper_display": float(tv_upper),
                      "elapsed_seconds": time.perf_counter() - started}))


if __name__ == "__main__":
    main()
