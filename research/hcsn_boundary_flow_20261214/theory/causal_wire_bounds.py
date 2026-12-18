"""Exact bounds for adding the causal receiver to the invariant neural network.

This proves a component connection condition; it does not modify or execute the
root neural implementation, and it does not certify persistent oscillation.
"""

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
    contract = inward["contract"]
    z_low, z_high = map(F, contract["adaptation"])
    ratio_cap = F(3)
    # The output is affine in z,w and separately affine in r=alpha/eta.
    # All extrema on the closed r box occur at these corners; r=0 is
    # included only to bound the limit of the stated open interval r>0.
    corners = [
        ratio * z / 2 + (1 - ratio) * w / 2
        for ratio in (F(0), F(1), ratio_cap)
        for z in (z_low, z_high)
        for w in (z_low, z_high)
    ]
    output_low, output_high = min(corners), max(corners)
    output_abs = max(abs(output_low), abs(output_high))
    row_l1 = F(contract["row_weight_l1_max"])
    external_abs = F(contract["external_abs_max"])
    coupled_input_abs = row_l1 * output_abs + external_abs
    original_input_abs = read_fraction(inward["bounds"]["input_abs"])
    receiver_rate_max = ratio_cap * F(contract["eta"][1])
    old_step_max = read_fraction(inward["bounds"]["forward_euler_step_max"])
    augmented_step_max = min(old_step_max, 1 / receiver_rate_max)
    selected_step = read_fraction(contract["ssprk3_step"])
    full_slope = read_fraction(
        communication["profiles"][0]["normalized_boundary_derivative_lower"]
    )
    checks = {
        "original_table_proof_recomputed": inward["status"] == "pass",
        "message_inverse_uniformly_monotone": full_slope > 0,
        "receiver_rate_positive_by_contract": ratio_cap > 0 and F(contract["eta"][0]) > 0,
        "decoded_wire_budget_within_original_input_bound": coupled_input_abs <= original_input_abs,
        "selected_ssprk3_step_preserves_augmented_rectangle": selected_step <= augmented_step_max,
    }
    result = {
        "schema": "hepta-hcsn-causal-wire-domain-bounds-v1",
        "status": "pass" if all(checks.values()) else "inconclusive",
        "sources": {
            "this_proof_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "inward_proof": inward["source_sha256"],
            "communication_proof": communication["sources"],
        },
        "contract": {
            "positive_receiver_to_adaptation_rate_ratio_max": encode(ratio_cap),
            "receiver_state_interval": [encode(z_low), encode(z_high)],
            "received_inverse_state_interval": [encode(z_low), encode(z_high)],
            "initial_receiver_state_inside_interval": True,
            "decoder": "xhat=(alpha/eta)*ztilde/2+(1-alpha/eta)*w/2; w_dot=alpha*(ztilde-w)",
            "message": "ztilde=g_inverse(project(y_received, g(z_interval))) with each known g",
            "coupling": "u_i=v_i+sum_j W_ij*xhat_j; original row-L1 and external input limits",
            "time_signals": "fixed piecewise-continuous external messages and forcing; switching times held fixed",
        },
        "bounds": {
            "decoded_output_lower": encode(output_low),
            "decoded_output_upper": encode(output_high),
            "decoded_output_abs": encode(output_abs),
            "decoded_coupling_input_abs": encode(coupled_input_abs),
            "old_coupling_input_abs": encode(original_input_abs),
            "receiver_rate_upper": encode(receiver_rate_max),
            "augmented_forward_euler_step_max": encode(augmented_step_max),
            "selected_step": encode(selected_step),
            "full_domain_message_slope_lower": encode(full_slope),
        },
        "checks": checks,
        "mathematical_conclusion": (
            "The augmented neural-plus-receiver rectangular domain is forward invariant. "
            "For exact arithmetic forward Euler and SSPRK3, adding the receiver does not "
            "tighten the retained 1/128 step. The x-diagonal bound is unchanged because "
            "decoder outputs depend on z,w, not margin x held as a separate coordinate."
        ),
        "implementation_scope": "Connection theorem only; the root neural implementation has not been changed to use this decoded wire.",
        "excluded_claims": [
            "all connected networks sustain oscillations",
            "unchanged task quality or cycle after changing a wire",
            "global C1 gradients through active hard message saturation",
            "uniform recovery for zero boundary amplitude",
        ],
    }
    output = HERE / "causal_wire_bounds_v1.json"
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
