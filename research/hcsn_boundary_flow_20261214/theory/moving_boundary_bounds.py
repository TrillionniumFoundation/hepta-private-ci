"""Exact boundary-speed arithmetic and moving first-passage illustrations.

The pathwise comparison theorem is proved in MOVING_BOUNDARY_RISK_ZH.md.
Floating Gaussian evaluations below illustrate its analytic endpoints; they
are neither an interval enclosure of those endpoints nor simulated defaults.
The existing debt-loss feature R is not reclassified as a hitting probability.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path

from scipy.special import log_ndtr, ndtr


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_only": float(value)}


def passage(x, time, drift, sigma):
    scale = sigma*math.sqrt(time)
    a = (-x-drift*time)/scale
    c = (-x+drift*time)/scale
    reflected = math.exp(-2*drift*x/(sigma*sigma)+float(log_ndtr(c)))
    return float(ndtr(a))+reflected


def discounted_passage(x, time, drift, sigma, rate):
    nu = math.sqrt(drift*drift+2*rate*sigma*sigma)
    scale = sigma*math.sqrt(time)
    first = (nu-drift)*x/(sigma*sigma)+float(log_ndtr((-x-nu*time)/scale))
    second = -(nu+drift)*x/(sigma*sigma)+float(log_ndtr((-x+nu*time)/scale))
    return math.exp(first)+math.exp(second)


def derive(protocol):
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen identity mismatch: "+name)
    table = json.loads((ROOT/"reference/liquidity_field_table_v1.json").read_text())
    beta = [F(row[0]) for row in table["chebyshev_coefficients"]]
    half = F(table["liquidity_half"])
    low, high = map(F, table["margin_bounds"])
    amplitude = F(protocol["maximum_amplitude_binary64"])
    eta = F(protocol["maximum_eta_binary64"])
    beta_lipschitz = sum((j*j*abs(value) for j, value in enumerate(beta)), F(0))/half
    boundary_z = amplitude*beta_lipschitz
    z_speed = 2*eta*(high-low)
    boundary_speed = boundary_z*z_speed
    fixed_amplitude, fixed_eta = map(F, protocol["fixed_encoder_amplitude_eta_binary64"])
    fixed_speed = fixed_amplitude*beta_lipschitz*2*fixed_eta*(high-low)
    checks = {
        "same_table_bounds": low == -1 and high == F(.3),
        "positive_liquidity_half": half > 0,
        "whole_amplitude_box_inside_table": 0 < amplitude < half,
        "fixed_amplitude_inside_box": 0 < fixed_amplitude <= amplitude,
        "fixed_eta_inside_box": 0 < fixed_eta <= eta,
        "nonconstant_boundary": beta_lipschitz > 0,
        "positive_speed_bound": boundary_speed > 0,
        "fixed_speed_within_whole_box": fixed_speed <= boundary_speed,
    }
    illustrations = []
    for item in protocol["illustrations"]:
        x, time, drift, sigma, rate = (item[key] for key in ("x", "time", "drift", "sigma", "rate"))
        speed = float(fixed_speed)
        f_lo, f0, f_hi = [passage(x, time, drift+d, sigma) for d in (speed, 0., -speed)]
        g_lo, g0, g_hi = [discounted_passage(x, time, drift+d, sigma, rate)
                         for d in (speed, 0., -speed)]
        if not (0 <= f_lo <= f0 <= f_hi <= 1+2e-15 and
                0 <= g_lo <= g0 <= g_hi <= 1+2e-15):
            raise ArithmeticError("endpoint illustration violates expected ordering")
        illustrations.append({**item,
            "speed_bound_display": speed,
            "first_passage_lower_static_upper": [f_lo, f0, f_hi],
            "discounted_lower_static_upper": [g_lo, g0, g_hi],
            "uniform_absolute_error_upper_display": min(1., 2*x*speed/(sigma*sigma)),
            "relative_recovery_change_upper_display": math.expm1(speed*time)})
    return {
        "schema": "hcsn-moving-boundary-comparison-v1",
        "exact_arithmetic_checks_pass": all(checks.values()), "checks": checks,
        "protocol_sha256": sha(HERE/"moving_boundary_bounds_protocol_v1.json"),
        "source_sha256": protocol["source_sha256"],
        "bounds": {name: rational(value) for name, value in {
            "beta_liquidity_derivative_abs": beta_lipschitz,
            "boundary_z_abs_whole_box": boundary_z,
            "z_speed_abs_whole_box": z_speed,
            "boundary_speed_abs_whole_box": boundary_speed,
            "boundary_speed_abs_fixed_encoder": fixed_speed}.items()},
        "endpoint_illustrations_binary64": illustrations,
        "scope": protocol["scope"],
        "simulated_trajectories": 0,
        "new_training_runs": 0,
        "current_debt_loss_R_identified_with_first_passage": False,
        "stochastic_state_box_invariance_proven": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = json.loads((HERE/"moving_boundary_bounds_protocol_v1.json").read_text())
    result = derive(protocol)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"exact_arithmetic_checks_pass": result["exact_arithmetic_checks_pass"],
        "bounds_display_only": {k: v["display_only"] for k, v in result["bounds"].items()},
        "illustrations": len(result["endpoint_illustrations_binary64"])}, indent=2))
    if not result["exact_arithmetic_checks_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
