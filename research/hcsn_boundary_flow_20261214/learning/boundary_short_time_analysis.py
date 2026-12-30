"""Exact formal-series checks and scalar anchor evaluation; no trajectories."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from numpy.polynomial.chebyshev import chebder, chebval
from numpy.polynomial.polynomial import polyder, polyval

ROOT = Path(__file__).resolve().parents[1]
DEGREE = 4
EXPECTED = {
    "learning/vectorized_torch_smooth.py": "3af8424c335a5629573aef066ce437db1f7d2003ff0d65a85adbbb2ada323831",
    "learning/speech_boundary_models.py": "b8509b916722ac7b8ef80680e79e5a5538c199aa3a7a1d8124333fbe267a8d12",
    "reference/liquidity_field_table_v1.json": "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def poly(constant=0):
    return [F(constant)]+[F(0)]*DEGREE


def add(left, right):
    return [a+b for a, b in zip(left, right)]


def scale(value, coefficient):
    return [F(coefficient)*item for item in value]


def multiply(left, right):
    return [sum((left[j]*right[k-j] for j in range(k+1)), F(0)) for k in range(DEGREE+1)]


def power(value, exponent):
    result = poly(1)
    for _ in range(exponent):
        result = multiply(result, value)
    return result


def shift(value, coefficient):
    return [F(0)]+scale(value, coefficient)[:-1]


def advance(state, rhs, steps, last_weight):
    def euler(value):
        return [add(y, shift(f, F(1, steps))) for y, f in zip(value, rhs(value))]
    first = euler(state)
    second_euler = euler(first)
    second = [add(y, scale(add(v, scale(y, -1)), F(1, 4))) for y, v in zip(state, second_euler)]
    third_euler = euler(second)
    return [add(y, scale(add(v, scale(y, -1)), last_weight)) for y, v in zip(state, third_euler)]


def series_examples(steps, last_weight):
    # The unique degree-four nonlinear monomial is eta*Q*a^2. Set its
    # factors to1 after separating its time grading in the accompanying proof.
    def nonlinear(y):
        return [add(poly(1), scale(multiply(y[0], y[0]), F(1, 2))), scale(y[0], 2)]
    def linear(y):
        return [poly(1), scale(y[0], 2)]
    # x1'=1,z1'=2*x1,x2'=z1,z2'=2*x2 isolates a row-contrast W path.
    def four_link(y):
        return [poly(1), scale(y[0], 2), y[1], scale(y[2], 2)]
    full, sibling, connection = [poly(), poly()], [poly(), poly()], [poly() for _ in range(4)]
    for _ in range(steps):
        full = advance(full, nonlinear, steps, last_weight)
        sibling = advance(sibling, linear, steps, last_weight)
        connection = advance(connection, four_link, steps, last_weight)
    return {"input_T2": sibling[1][2], "nonlinear_difference_T4": full[1][4]-sibling[1][4],
            "row_contrast_T4": connection[3][4],
            "nonlinear_lower_orders": [full[1][k]-sibling[1][k] for k in range(4)],
            "row_contrast_lower_orders": connection[3][:4]}


def exact_number(value):
    return {"numerator": value.numerator, "denominator": value.denominator, "decimal_summary": float(value)}


def all_n_polynomial_identities():
    n = [F(0), F(1), F(0), F(0), F(0)]
    nm1, nm2, nm3 = [add(n, poly(-j)) for j in (1, 2, 3)]
    s1 = scale(multiply(n, nm1), F(1, 2))
    s2 = scale(multiply(multiply(n, nm1), add(scale(n, 2), poly(-1))), F(1, 6))
    s3 = scale(multiply(power(n, 2), power(nm1, 2)), F(1, 4))
    nonlinear_sum = add(add(scale(s3, F(1, 3)), scale(s2, F(1, 2))),
                        add(scale(s1, F(1, 3)), scale(n, F(1, 6))))
    nonlinear_target = scale(add(power(n, 4), n), F(1, 12))
    # Coefficient of t^4 in (1+t+t^2/2+t^3/6)^n.
    four_ones = scale(multiply(multiply(multiply(n, nm1), nm2), nm3), F(1, 24))
    two_ones_one_two = scale(multiply(multiply(n, nm1), nm2), F(1, 4))
    two_twos = scale(multiply(n, nm1), F(1, 8))
    one_one_one_three = scale(multiply(n, nm1), F(1, 6))
    linear_sum = scale(add(add(four_ones, two_ones_one_two), add(two_twos, one_one_one_three)), 4)
    linear_target = scale(add(power(n, 4), scale(n, -1)), F(1, 6))
    return {"nonlinear_sum_identity": nonlinear_sum == nonlinear_target,
            "linear_chain_identity": linear_sum == linear_target,
            "nonlinear_polynomial_coefficients": [str(x) for x in nonlinear_sum],
            "linear_chain_polynomial_coefficients": [str(x) for x in linear_sum]}


def anchor_values(table):
    matrix = np.asarray(table["chebyshev_coefficients"], dtype=float)
    mid, half, state_scale = [table[key] for key in ("liquidity_mid", "liquidity_half", "state_scale")]
    x, z, amplitude, eta, kappa, gain, recovery = .05, .1, .0004, .7, 2., 1.62, .03
    tangent = np.tanh(z)
    field_argument = (mid+amplitude*tangent-mid)/half
    wire_argument = amplitude*tangent/half
    coefficients = chebval(field_argument, matrix)
    p, q, coordinate = coefficients[2:33], coefficients[33:64], x/state_scale
    call = x*x*polyval(coordinate, p)
    call_x = 2*x*polyval(coordinate, p)+x*x*polyval(coordinate, polyder(p))/state_scale
    risk = 1-coefficients[1]*(1+x)+x*x*polyval(coordinate, q)
    risk_x = -coefficients[1]+2*x*polyval(coordinate, q)+x*x*polyval(coordinate, polyder(q))/state_scale
    risk_xx = (2*polyval(coordinate, q)+4*x*polyval(coordinate, polyder(q))/state_scale
               +x*x*polyval(coordinate, polyder(q, 2))/state_scale**2)
    stiffness = 1+.25*call/(1+call)
    stiffness_x = .25*call_x/(1+call)**2
    boundary_z = chebval(field_argument, chebder(matrix[:, 0]))*amplitude/half*(1-tangent*tangent)
    message = chebval(wire_argument, matrix[:, 0])/.001
    message_z = chebval(wire_argument, chebder(matrix[:, 0]))*amplitude/half/.001*(1-tangent*tangent)
    sys.path.insert(0, str(ROOT))
    from smooth_receiver import SmoothNoisyFlow
    frozen = SmoothNoisyFlow(np.zeros((1, 1)))
    theta = np.array([.5, eta, amplitude, kappa])
    native_message, native_gz, _ = frozen.boundary_differentials(np.array([z]), theta)
    native_receiver, inverse_p, _ = frozen.inverse_smooth(native_message, np.array(amplitude))
    native_delta = float(native_receiver[0]-z)
    alpha = eta*kappa
    decoded_anchor = (kappa*float(native_receiver[0])+(1-kappa)*z)/2
    local_x = -stiffness-gain*risk_x-2*eta*boundary_z
    difference_hessian = -2*stiffness_x-gain*risk_xx
    coeff = eta*message_z*difference_hessian/12
    return {"scope": "Scalar binary64 evaluations of frozen formulas; no interval endpoints and no trajectory or training.",
        "field_argument": float(field_argument), "wire_argument": float(wire_argument),
        "argument_roundoff_difference": float(field_argument-wire_argument),
        "call": float(call), "call_x": float(call_x), "K": float(stiffness), "K_x": float(stiffness_x),
        "R": float(risk), "R_x": float(risk_x), "R_xx": float(risk_xx), "neural_boundary_z": float(boundary_z),
        "message": float(message), "message_z": float(message_z), "native_message": native_message.tolist(),
        "native_receiver": native_receiver.tolist(), "native_receiver_delta": native_delta,
        "native_receiver_z": float((inverse_p*native_gz)[0]), "native_decoded_anchor": decoded_anchor,
        "native_initial_w_derivative": alpha*native_delta,
        "A_local_x": float(local_x), "financial_minus_linearized_Dxx_rhs_x": float(difference_hessian),
        "input_message_T2_per_drive": eta*float(message_z),
        "financial_minus_linearized_message_T4_per_drive_squared": float(coeff),
        "time_constants": {"h": 1/recovery, "z": 1/eta, "w": 1/alpha},
        "fixed_target_relaxation_fraction_over_point75": {"h": float(-np.expm1(-recovery*.75)),
            "z": float(-np.expm1(-eta*.75)), "w": float(-np.expm1(-alpha*.75))},
        "first_frame_leading_term_only_at_abs_drive_point075": {
            "input_message_T2": eta*float(message_z)*.075*(1/8)**2,
            "financial_curvature_message_T4": float(coeff)*.075**2*(1/8)**4,
            "not_a_remainder_or_quality_bound": True}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh formal-series result required")
    identities = {name: sha(ROOT/name) for name in EXPECTED}
    if identities != EXPECTED:
        raise ValueError("frozen encoder/source identity changed")
    rows = []
    rounded = F.from_float(2/3)
    s = F(3, 2)*rounded
    for steps in (1, 2, 16, 96):
        ideal = series_examples(steps, F(2, 3))
        actual_weight = series_examples(steps, rounded)
        targets = {"input_T2": F(1), "nonlinear_difference_T4": F(1, 12)*(1+F(1, steps**3)),
                   "row_contrast_T4": F(1, 6)*(1-F(1, steps**3))}
        checks = {key: ideal[key] == expected for key, expected in targets.items()}
        checks.update(nonlinear_lower_orders_zero=all(x == 0 for x in ideal["nonlinear_lower_orders"]),
                      row_contrast_lower_orders_zero=all(x == 0 for x in ideal["row_contrast_lower_orders"]),
                      rounded_weight_input_formula=actual_weight["input_T2"] == s*s+(s-s*s)/steps)
        rows.append({"fixed_step_count": steps, "checks": checks, "pass": all(checks.values()),
                     "exact_two_thirds_coefficients": {key: exact_number(ideal[key]) for key in targets},
                     "binary64_two_thirds_as_exact_rational": {key: exact_number(actual_weight[key]) for key in targets},
                     "absolute_coefficient_perturbation": {key: exact_number(actual_weight[key]-ideal[key]) for key in targets}})
    identities_check = all_n_polynomial_identities()
    table = json.loads((ROOT/"reference/liquidity_field_table_v1.json").read_text())
    prior_path = ROOT/"theory/causal_return_preparation_v1.json"
    prior = json.loads(prior_path.read_text())
    period = prior["refined"]["return_time"]
    result = {"schema": "hcsn-boundary-short-time-formal-analysis-v1",
        "source_sha256": identities, "analysis_source_sha256": sha(__file__),
        "formal_degree": DEGREE, "fixed_step_checks": rows, "all_n_polynomial_identities": identities_check,
        "anchor_scalar_evaluation": anchor_values(table),
        "historical_period_comparison": {"source_sha256": sha(prior_path), "return_time": period,
            "source_theta": prior["theta"], "source_drive": prior["drive"],
            "point75_fraction": .75/period, "period_over_point75": period/.75,
            "different_model_and_trajectory": True, "period_existence_or_attraction_proven_here": False},
        "pass": all(row["pass"] for row in rows) and identities_check["nonlinear_sum_identity"] and identities_check["linear_chain_identity"],
        "ode_or_encoder_trajectory_executed": False, "training_or_real_data_access": False,
        "scope": "Exact rational truncated formal algebra, universal polynomial sum identities, and scalar anchor evaluations. Fixed-n Taylor coefficients are not a finite-horizon error bound or an exact derivative of literal IEEE rounding."}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "pass": result["pass"], "checks": [row["checks"] for row in rows]}, indent=2))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
