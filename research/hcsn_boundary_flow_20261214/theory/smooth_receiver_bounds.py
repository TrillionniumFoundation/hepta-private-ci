"""Exact rational consequences of the already derived boundary slope bounds."""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from math import factorial
from pathlib import Path

from boundary_channel_bounds import prove, read_fraction
from inward_bounds import derive, encode


HERE = Path(__file__).resolve().parent


def derive_receiver_bounds():
    communication, inward = prove(), derive()
    profile = communication["profiles"][0]
    m = F(.0003) / F(.0004) * read_fraction(profile["normalized_boundary_derivative_lower"])
    maximum = F(.00049) / F(.0004) * read_fraction(profile["normalized_boundary_derivative_upper"])
    lower, upper, core_lower, core_upper = F(-2.), F(.6), F(-.24), F(.4)
    fraction = F(.001)
    width_upper = fraction * (upper - lower) * maximum
    core_gap_lower = m * (core_lower - lower) - width_upper
    core_gap_upper = m * (upper - core_upper) - width_upper
    decoded = [k*r/2 + (1-k)*w/2 for k,r,w in
               itertools.product([F(.5), F(3.)], [lower, upper], [lower, upper])]
    decoded_abs = max(map(abs, decoded))
    drive_bound, gain_bound, rest = F(.05), F(.5), F(.05)
    input_bound = drive_bound + gain_bound * decoded_abs
    original_input_bound = read_fraction(inward["bounds"]["input_abs"])
    lambda_bound = read_fraction(inward["bounds"]["margin_diagonal_decay"])
    table = json.loads((HERE.parent / "reference/liquidity_field_table_v1.json").read_text())
    coefficients = [F(row[0]) for row in table["chebyshev_coefficients"]]
    half = F(table["liquidity_half"])
    # max |T_j''| = j^2*(j^2-1)/3 on [-1,1].
    beta_second = sum((abs(c)*j*j*(j*j-1)/3 for j,c in enumerate(coefficients)), F(0)) / half**2
    beta_lower = read_fraction(inward["bounds"]["b_ell_lower"])
    beta_upper = read_fraction(inward["bounds"]["b_ell_upper"])
    exact_initial_error = (beta_upper-beta_lower)/beta_lower
    newton_factor = F(.00049)*beta_second/(2*beta_lower)
    initial_error_envelope, factor_envelope = F(1,100), F(1,100)
    newton_errors = [initial_error_envelope]
    for _ in range(6):
        newton_errors.append(factor_envelope*newton_errors[-1]**2)
    exp_two_upper = read_fraction(profile["exp_abs_z_upper"])
    tanh_two_upper = (exp_two_upper**2-1)/(exp_two_upper**2+1)
    root_abs_bound = F(97,100)
    iterate_abs_bound = root_abs_bound+initial_error_envelope
    # tanh(.6)>.5 and tanh(2)>.5: positive exponential series suffice.
    exp_one_point_two_lower = sum(((2*upper)**j/F(factorial(j)) for j in range(4)), F(0))
    t_endpoint_gap = fraction*beta_lower/(2*beta_upper)
    inverse_z_error = newton_errors[-1]/(1-iterate_abs_bound**2)
    newton_derivative_error = F(1,20)*newton_errors[-2]
    inverse_z_derivative_error = (newton_derivative_error + 2*iterate_abs_bound*newton_errors[-1])/(1-iterate_abs_bound**2)
    phi_error = inverse_z_error/2
    finite_static_absolute = (rest+drive_bound+gain_bound*phi_error)/(1-gain_bound)
    finite_static_rhs = drive_bound+gain_bound*(finite_static_absolute+phi_error)
    k_rest_lower = 1+F(.25)*(rest**2*read_fraction(inward["bounds"]["P_lower"]))/(
        1+rest**2*read_fraction(inward["bounds"]["P_lower"]))
    finite_static_lower = rest-finite_static_rhs
    finite_static_upper = rest+finite_static_rhs/k_rest_lower
    h_slope = read_fraction(inward["bounds"]["constant_input_equilibrium_slope_lower"])
    finite_contraction = gain_bound*(1+inverse_z_derivative_error)/h_slope
    core_x_lower, core_x_upper = F(-.12), F(.2)
    core_rhs_abs = drive_bound+gain_bound*(max(abs(core_x_lower),abs(core_x_upper))+phi_error)
    finite_static_displacement = gain_bound*phi_error/(h_slope-gain_bound)
    static_absolute = (rest + drive_bound) / (1 - gain_bound)
    static_lower = rest - drive_bound - gain_bound * static_absolute
    static_upper = rest + drive_bound + gain_bound * static_absolute
    checks = {
        "recomputed_inward_bounds_pass": inward["status"] == "pass",
        "recomputed_communication_bounds_pass": communication["status"] == "pass",
        "strict_positive_inverse_slope": m > 0,
        "nonempty_projection_identity_interval": 0 < fraction < F(1, 2),
        "core_message_below_upper_transition": core_gap_upper > 0,
        "core_message_above_lower_transition": core_gap_lower > 0,
        "core_contains_zero_for_absolute_shrink": core_lower < 0 < core_upper,
        "arbitrary_noise_retains_original_input_budget": input_bound <= original_input_bound,
        "receiver_diagonal_within_existing_step_bound": F(1.2) * F(3.) <= lambda_bound,
        "proposed_ssprk_step_within_bound": F(1, 128) * lambda_bound <= 1,
        "all_noise_free_equilibria_adapt_inside_identity_core":
            2*static_lower >= core_lower and 2*static_upper <= core_upper,
        "initial_newton_error_below_envelope": exact_initial_error <= initial_error_envelope,
        "newton_quadratic_factor_below_envelope": newton_factor <= factor_envelope,
        "root_absolute_bound": tanh_two_upper < root_abs_bound,
        "all_unclipped_newton_iterates_inside_table": iterate_abs_bound < F(.99) and
            F(.00049)*iterate_abs_bound <= half,
        "newton_error_envelope_contracts": factor_envelope*initial_error_envelope < 1,
        "t_endpoints_separated_by_more_than_one": exp_one_point_two_lower > 3 and 1+F(4)>3,
        "final_newton_error_below_projection_interior_gap": newton_errors[-1] < t_endpoint_gap,
        "derivative_error_induction": F(101,5000)*(1+F(1,100))+F(1,50) <= F(1,20),
        "derivative_error_stays_below_initial_envelope": F(1,20)*initial_error_envelope < F(1,100),
        "finite_newton_equilibria_strictly_in_core": finite_static_lower>core_x_lower and finite_static_upper<core_x_upper,
        "finite_newton_core_map_covers_lower_rhs": core_x_lower-rest < -core_rhs_abs,
        "finite_newton_core_map_covers_upper_rhs": k_rest_lower*(core_x_upper-rest)>core_rhs_abs,
        "finite_newton_core_inverse_map_contracts": 0<finite_contraction<1,
    }
    bounds = {
        "uniform_message_slope_lower": m,
        "uniform_message_slope_upper": maximum,
        "width_fraction_binary64": fraction,
        "message_width_upper": width_upper,
        "message_bias_vs_hard_projection_upper": width_upper / 2,
        "decoded_z_bias_vs_clean_identity_upper": width_upper / (2*m),
        "decoded_z_noise_lipschitz_upper": 1/m,
        "lower_core_identity_gap": core_gap_lower,
        "upper_core_identity_gap": core_gap_upper,
        "decoded_output_lower": min(decoded), "decoded_output_upper": max(decoded),
        "connected_input_absolute_upper": input_bound,
        "original_input_absolute_upper": original_input_bound,
        "noise_free_equilibrium_margin_lower": static_lower,
        "noise_free_equilibrium_margin_upper": static_upper,
        "beta_second_absolute_upper": beta_second,
        "newton_initial_t_error_upper": exact_initial_error,
        "newton_quadratic_error_factor_upper": newton_factor,
        "unclipped_iterate_absolute_upper": iterate_abs_bound,
        "projection_inverse_t_endpoint_gap_lower": t_endpoint_gap,
        "six_stage_t_error_envelope": newton_errors[-1],
        "six_stage_z_error_envelope": inverse_z_error,
        "six_stage_t_root_derivative_error_envelope": newton_derivative_error,
        "six_stage_z_root_derivative_error_envelope": inverse_z_derivative_error,
        "finite_newton_static_margin_lower": finite_static_lower,
        "finite_newton_static_margin_upper": finite_static_upper,
        "finite_newton_core_contraction": finite_contraction,
        "finite_newton_static_margin_displacement_upper": finite_static_displacement,
    }
    return {
        "schema": "hcsn-c1-saturating-receiver-bounds-v1",
        "status": "pass" if all(checks.values()) else "inconclusive",
        "checks": checks, "bounds": {key: encode(value) for key,value in bounds.items()},
        "sources": {"proof_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "communication": communication["sources"], "inward": inward["source_sha256"]},
        "algebra": {
            "lower_transition": "P=L+d/2+(y-L)^2/(2*d); derivative=(y-L)/d in [0,1]",
            "upper_transition": "P=U-d/2-(U-y)^2/(2*d); derivative=(U-y)/d in [0,1]",
            "joins": "value and first partials match constants/identity, including moving endpoints",
            "projection_difference": "0<=|P_d(y)-hard_project(y)|<=d/2 globally",
            "noise_to_inverse": "|g_inverse(P_d(g(z)+n))-z| <= (|n|+d/2)/m",
            "ideal_equilibrium_shrink": "phi(x)=g_inverse(P_d(g(2*x)))/2 lies between 0 and x",
            "equilibrium_bound": "|x_i-rest|<=drive_bound+gain_bound*||x||_infinity, hence ||x||<=.2",
            "ideal_static_preservation": "with the ideal exact inverse, all equilibria enter the identity core; the old unique equilibrium remains and no new in-domain equilibrium appears",
            "unclipped_newton": "E0<=.01, E_(j+1)<=.01 E_j^2; all iterations remain in |t|<.98, and after six stages the error is below the exact-root endpoint gap",
            "newton_derivative": "For differentiation by the exact root t*, D0<=.01 and D_(j+1)<=.0202 E_j(1+D_j)+.02 E_j<=.05 E_j",
            "finite_static": "The finite-six-stage real graph also has exactly one in-domain equilibrium; its margin differs from the ideal old equilibrium by at most gain*eps_phi/(H_min-gain). This is a nonzero bound, not exact preservation.",
        },
        "scope": "Exact real interpretation of frozen coefficients and of the six-stage arithmetic graph. Tiny Newton bounds are truncation bounds, NOT floating-point execution error. Ideal-inverse and finite-Newton static conclusions are separate. Piecewise continuous exogenous noise; matched positive amplitude. No closed-loop trajectory error or nonvanishing-gradient claim.",
    }


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh output required")
    result=derive_receiver_bounds()
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"status":result["status"],"checks":result["checks"],
                      "bounds":{k:v["display_only"] for k,v in result["bounds"].items()}},indent=2))
    if result["status"]!="pass":
        raise SystemExit(1)


if __name__=="__main__":
    main()
