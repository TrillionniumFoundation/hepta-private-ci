"""Exact static-equilibrium bounds for the clean decoded-wire network only."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from boundary_channel_bounds import prove, read_fraction
from inward_bounds import derive, encode


HERE = Path(__file__).resolve().parent


def main():
    inward = derive()
    communication = prove()
    values, contract = inward["bounds"], inward["contract"]
    low, high = map(F, contract["margin"])
    core_low, core_high = map(F, contract["core"])
    rest = F(.05)
    weight_bound = F(contract["row_weight_l1_max"])
    drive_bound = F(contract["external_abs_max"])
    monotonicity = read_fraction(values["constant_input_equilibrium_slope_lower"])
    # At L<0, the frozen call A is identically zero; at U, K>=1.
    h_left = low - rest - read_fraction(values["force_lower_face"])
    h_right_lower = high - rest - read_fraction(values["force_upper_face"])
    rhs_abs_on_full_box = drive_bound + weight_bound * max(abs(low), abs(high))
    contraction = weight_bound / monotonicity
    input_inverse_bound = 1 / (monotonicity - weight_bound)
    fixed_point_error_factor = 1 / (1 - contraction)

    centered_radius = (drive_bound + weight_bound * abs(rest)) / (1 - weight_bound)
    equilibrium_low = rest - centered_radius
    equilibrium_coarse_high = rest + centered_radius
    steady_input_abs = drive_bound + weight_bound * max(
        abs(equilibrium_low), abs(equilibrium_coarse_high)
    )
    p_lower = read_fraction(values["P_lower"])
    a_at_rest_lower = rest * rest * p_lower
    k_above_rest_lower = 1 + F(.25) * a_at_rest_lower / (1 + a_at_rest_lower)
    equilibrium_high = rest + steady_input_abs / k_above_rest_lower
    scalar_derivative_upper_at_equilibrium = (
        read_fraction(values["K_upper"])
        + centered_radius * F(.25) * read_fraction(values["equilibrium_Ax_total_upper"])
    )
    matrix_norm_upper = scalar_derivative_upper_at_equilibrium + weight_bound
    matrix_condition_upper = matrix_norm_upper * input_inverse_bound
    amplitude_min = F(.0003)
    declared_amplitude = F(.0004)
    amplitude_ratio = amplitude_min / declared_amplitude
    inverse_slope_lower = amplitude_ratio * read_fraction(
        communication["profiles"][0]["normalized_boundary_derivative_lower"]
    )
    checks = {
        "original_full_parameter_box_proof_recomputed": inward["status"] == "pass",
        "full_box_total_equilibrium_call_derivative_nonnegative":
            read_fraction(values["equilibrium_Ax_factor_lower"]) > 0,
        "left_scalar_endpoint_covers_all_rhs": h_left < -rhs_abs_on_full_box,
        "right_scalar_endpoint_covers_all_rhs": h_right_lower > rhs_abs_on_full_box,
        "scalar_inverse_contraction": 0 <= contraction < 1,
        "strict_matrix_diagonal_margin": monotonicity > weight_bound,
        "equilibrium_lower_strictly_inside_core": equilibrium_low > core_low,
        "equilibrium_coarse_upper_in_core": equilibrium_coarse_high <= core_high,
        "equilibrium_refined_upper_strictly_inside_core": equilibrium_high < core_high,
        "positive_message_inverse_for_entire_positive_amplitude_box": inverse_slope_lower > 0,
        "positive_equilibrium_scalar_derivative_upper":
            scalar_derivative_upper_at_equilibrium >= monotonicity,
    }
    bounds = {
        "full_box_equilibrium_scalar_slope_lower": monotonicity,
        "scalar_H_left": h_left,
        "scalar_H_right_lower": h_right_lower,
        "full_box_rhs_abs_upper": rhs_abs_on_full_box,
        "inverse_iteration_contraction": contraction,
        "iteration_residual_error_multiplier": fixed_point_error_factor,
        "input_lipschitz_and_equation_residual_error_multiplier": input_inverse_bound,
        "equilibrium_centered_radius": centered_radius,
        "equilibrium_margin_lower": equilibrium_low,
        "equilibrium_margin_coarse_upper": equilibrium_coarse_high,
        "equilibrium_input_abs_upper": steady_input_abs,
        "K_above_rest_lower": k_above_rest_lower,
        "equilibrium_margin_refined_upper": equilibrium_high,
        "equilibrium_gap_to_lower_core": equilibrium_low - core_low,
        "equilibrium_gap_to_upper_core": core_high - equilibrium_high,
        "equilibrium_scalar_derivative_upper": scalar_derivative_upper_at_equilibrium,
        "equilibrium_matrix_norm_infinity_upper": matrix_norm_upper,
        "equilibrium_matrix_condition_infinity_upper": matrix_condition_upper,
        "actual_binary64_amplitude_ratio": amplitude_ratio,
        "new_parameter_box_message_slope_lower": inverse_slope_lower,
    }
    result = {
        "schema": "hepta-hcsn-clean-causal-equilibrium-bounds-v1",
        "status": "pass" if all(checks.values()) else "inconclusive",
        "sources": {
            "this_proof_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "inward_proof": inward["source_sha256"],
            "communication_proof": communication["sources"],
        },
        "contract": {
            "network": "clean decoded-boundary wire, constant exogenous input, fixed matched calibration",
            "physical_weight_row_l1_upper": encode(weight_bound),
            "constant_drive_abs_upper": encode(drive_bound),
            "positive_amplitude_box": [encode(amplitude_min), encode(F(.00049))],
            "eta_box": contract["eta"],
            "receiver_ratio_box": [.5, 3.0],
            "scalar_equation": "H_e(x)=K(x,ell0+e*tanh(2*x))*(x-.05)-C(x)",
            "equilibrium": "H_e(x)=v+W*x; z=w=2*x; h=1.62*R(x,ell0+e*tanh(2*x))",
            "differentiated_H": "Total derivative includes A_x+2*e*sech(2*x)^2*A_ell",
            "original_H_slope_parameter_scope": "Recomputed over |e|<=.00049; the positive prototype box is a subset",
        },
        "checks": checks,
        "bounds": {key: encode(value) for key, value in bounds.items()},
        "conclusions": [
            "Unique equilibrium in the entire declared rectangular state domain for any finite graph satisfying the stated row bound",
            "All equilibrium margins lie strictly inside the force-free core",
            "Same unique in-domain equilibrium with the confinement force removed, without claiming global invariance of that unconfined flow",
            "Global static input Lipschitz bound and a posteriori equation-residual error bound",
            "Finite-dimensional equilibrium implicit derivative and matrix condition bound",
        ],
        "not_implied": [
            "dynamic stability of the equilibrium",
            "absence or persistence of periodic orbits",
            "time-dependent input-to-state stability",
            "unique equilibrium for the earlier normalized-boundary wire",
            "task quality, training advantage, or zero-derivative parameter effect on transients",
        ],
        "arithmetic": "All displayed bounds are recomputed with exact Fraction arithmetic; JSON decimals are display only.",
    }
    output = HERE / "causal_equilibrium_bounds_v1.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "status": result["status"],
        "bounds": {key: value["display_only"] for key, value in result["bounds"].items()},
        "checks": checks,
    }, indent=2))
    if result["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
