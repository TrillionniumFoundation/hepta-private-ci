"""Rational lower gains for the boundary-memory communication subsystem.

The nonlinear boundary derivative is bounded directly from the retained table.
Exponential and square-root bounds use integer/rational arithmetic. No earlier
bound receipt, floating simulation or sampled derivative supplies a premise.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from math import isqrt
from pathlib import Path

from inward_bounds import derive, encode


HERE = Path(__file__).resolve().parent


def exp_upper(value, terms=30):
    """Taylor sum through n and a geometric majorant of the positive tail."""
    if value < 0 or value >= terms + 2:
        raise ValueError("nonnegative Taylor argument below n+2 required")
    term, total = F(1), F(1)
    for k in range(1, terms + 1):
        term *= value / k
        total += term
    next_term = term * value / (terms + 1)
    return total + next_term / (1 - value / (terms + 2))


def sqrt_upper(value, digits=30):
    scale = 10**digits
    root = isqrt(value.numerator * scale * scale // value.denominator)
    lower = F(root, scale)
    return lower if lower*lower == value else F(root+1, scale)


def read_fraction(value):
    return F(int(value["numerator"]), int(value["denominator"]))


def prove():
    inward = derive()
    if inward["status"] != "pass":
        raise ValueError("inward-field prerequisites failed")
    bounds = inward["bounds"]
    derivative_low = read_fraction(bounds["b_ell_lower"])
    derivative_high = read_fraction(bounds["b_ell_upper"])
    amplitude, eta, normalization = map(F, (.0004, .7, .001))
    speed_upper = (
        read_fraction(bounds["K_upper"])*(F(.05)-F(-1.))
        + F(1.62)*read_fraction(bounds["R_upper"]) + F(1.62)
        + read_fraction(bounds["input_abs"]) + read_fraction(bounds["transport_abs"]) + F(4))
    profiles = []
    for name, z_low, z_high in (("full_invariant_state_domain", F(-2.), F(.6)),
                                ("force_free_core_history", F(-.24), F(.4))):
        limit = max(abs(z_low), abs(z_high))
        exponential_upper = exp_upper(limit)
        # q+1/q increases for q>=1, so this is a lower bound on sech(limit)^2.
        sech_square_low = 4/(exponential_upper+1/exponential_upper)**2
        message_derivative_low = amplitude*derivative_low*sech_square_low/normalization
        message_derivative_high = amplitude*derivative_high/normalization
        frequency_gains = []
        for omega in (F(0), F(1), F(10)):
            denominator_upper = sqrt_upper(eta*eta+omega*omega)
            gain_low = 2*eta*message_derivative_low/denominator_upper
            frequency_gains.append({
                "angular_frequency_cap": encode(omega),
                "margin_to_message_l2_gain_lower": encode(gain_low),
                "margin_to_message_l2_gain_upper": encode(2*message_derivative_high),
                "decoder_noise_l2_gain_upper": encode(1/gain_low),
            })
        profiles.append({
            "name": name, "z_interval": [encode(z_low), encode(z_high)],
            "exp_abs_z_upper": encode(exponential_upper),
            "sech_squared_lower": encode(sech_square_low),
            "normalized_boundary_derivative_lower": encode(message_derivative_low),
            "normalized_boundary_derivative_upper": encode(message_derivative_high),
            "frequency_gains": frequency_gains,
        })
    checks = {
        "underlying_table_inequalities_recomputed": inward["status"] == "pass",
        "positive_known_amplitude": amplitude > 0,
        "positive_adaptation_rate": eta > 0,
        "monotone_boundary_derivative": derivative_low > 0,
        "all_uniform_message_slopes_positive": all(
            read_fraction(p["normalized_boundary_derivative_lower"]) > 0 for p in profiles),
    }
    return {
        "schema": "hepta-hcsn-boundary-bandwidth-bounds-v1",
        "status": "pass" if all(checks.values()) else "inconclusive",
        "sources": {"inward_proof_sha256": inward["source_sha256"]["proof_script"],
                    "table_sha256": inward["source_sha256"]["table"],
                    "field_sha256": inward["source_sha256"]["field"],
                    "this_proof_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "contract": {"amplitude": encode(amplitude), "eta": encode(eta),
                     "message_scale": encode(normalization),
                     "output": "y=beta(ell0+amplitude*tanh(z))/.001",
                     "memory": "z_dot=eta*(2*x-z)",
                     "signal_class": "known-bandwidth periodic margins with their unique steady periodic adaptation state; also finite DFT samples of that bandlimited state"},
        "checks": checks, "profiles": profiles,
        "invariant_network_margin_speed_abs_upper": encode(speed_upper),
        "proof": {
            "nonlinear_part": "On each stated z interval, m<=g'(z)<=M; hence m*|z1-z2|<=|g(z1)-g(z2)|<=M*|z1-z2|.",
            "filter": "Fourier multiplier 2*eta/(eta+i*omega); Parseval gives a lower gain for |omega|<=Omega and upper gain 2.",
            "decoder": "Project noisy y onto g(z_interval), invert monotone g, project z onto known frequency band, then apply (I+D/eta)/2. L2 error <= noise_L2 / lower_gain.",
            "state_claim": "The decoded target is the margin trace x, not all three hidden coordinates at one instant.",
            "finite_bandwidth_is_necessary": "The linear memory multiplier tends to zero at unbounded frequency; no uniform unrestricted margin-to-boundary lower gain is claimed."},
        "nonbandlimited_periodic_extension": {
            "decoder_error": "noise_L2/lower_gain + norm((I-P_Omega)*x)_L2",
            "H1_tail_bound": "norm((I-P_Omega)*x)_L2 <= norm(x_dot)_L2/Omega",
            "speed_bound_scope": "Any periodic trajectory of the declared confined network; existence or periodicity is not inferred from this bound."},
        "arithmetic": "Exact Fraction and integer arithmetic, Taylor geometric remainder and integer sqrt enclosure; decimals are display only.",
        "remaining_scope": ["periodic-orbit existence or nonlinear network input-to-orbit stability",
                            "unknown amplitude/rate calibration", "causal zero-latency decoding",
                            "continuous-time noise inference from finite samples"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE/"boundary_channel_bounds_v1.json")
    args = parser.parse_args()
    result = prove()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({
        "status": result["status"],
        "profiles": [{"name": p["name"],
                      "message_slope_lower": p["normalized_boundary_derivative_lower"]["display_only"],
                      "message_slope_upper": p["normalized_boundary_derivative_upper"]["display_only"],
                      "gain_lower_by_frequency": [v["margin_to_message_l2_gain_lower"]["display_only"]
                                                  for v in p["frequency_gains"]]}
                     for p in result["profiles"]]}, indent=2))
    if result["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
