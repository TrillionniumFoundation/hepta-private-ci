"""Exact bounds for a no-uniform-refractory construction and rearming rule."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from inward_bounds import derive, bernstein, encode


ROOT = Path(__file__).resolve().parents[1]


def read_bound(value):
    return F(int(value["numerator"]), int(value["denominator"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("a new proof output path is required")
    inward = derive()
    if inward["status"] != "pass":
        raise ValueError("retained whole-domain bounds did not pass")
    b = {name: read_bound(value) for name, value in inward["bounds"].items()}
    table_path = ROOT/"reference/liquidity_field_table_v1.json"
    table = json.loads(table_path.read_text())
    coefficients = [[F(value) for value in row] for row in table["chebyshev_coefficients"]]
    half, scale = F(table["liquidity_half"]), F(table["state_scale"])
    rho0 = sum(((-1)**(k//2)*coefficients[k][1] for k in range(0, len(coefficients), 2)), F(0))
    g, epsilon, d = F(1.62), F(.03), F(.05)
    eta, amplitude, ratio, gain_max = F(.7), F(.0004), F(2), F(.5)
    h0 = g*(1-rho0)-d
    rho_ell_abs = sum((k*k*abs(coefficients[k][1]) for k in range(1, len(coefficients))), F(0))/half
    risk_rows = [
        [(F(1) if k == 0 else F(0))-row[1], -scale*row[1]]
        +[scale*scale*value for value in row[33:64]]
        for k, row in enumerate(coefficients)]
    positive_risk_ell_abs = sum((
        k*k*max(map(abs, bernstein(risk_rows[k]))) for k in range(1, len(risk_rows))), F(0))/half
    risk_ell_abs = max(rho_ell_abs, positive_risk_ell_abs)
    risk_z_abs = amplitude*risk_ell_abs
    risk_x_abs = max(abs(b["Rx_lower"]), abs(b["Rx_upper"]))
    boundary_z_abs = amplitude*b["b_ell_upper"]
    oscillatory_speed = F(1, 50)
    omega_min = F(32)
    # On [0,4*pi/Omega], pi<4, |x|<=A/Omega, |z|,|w|<=2A/Omega.
    coefficient = (
        oscillatory_speed*b["K_upper"]
        + d*F(.25)*b["P_upper"]*oscillatory_speed**2
        + g*risk_x_abs*oscillatory_speed
        + 2*g*risk_z_abs*oscillatory_speed
        + 16*epsilon*g
        + 4*eta*boundary_z_abs*oscillatory_speed
        + gain_max*(ratio+abs(1-ratio))*oscillatory_speed)
    convenient_coefficient = F(9, 10)
    drive_upper = oscillatory_speed+convenient_coefficient/omega_min
    whole_network_speed = (
        b["K_upper"]*(d-F(-1.))
        + g*b["R_upper"]+g+b["input_abs"]+b["transport_abs"]+F(4))
    rearm_margin = F(1, 50)
    minimum_counted_interval = 2*rearm_margin/whole_network_speed
    checks = {
        "initial_h_strictly_inside_state_interval": 0 < h0 < g,
        "prescribed_x_inside_force_free_core": oscillatory_speed/omega_min < min(-F(-.12), F(.2)),
        "linear_z_w_bounds_inside_state_box": 2*oscillatory_speed/omega_min < min(F(2), F(.6)),
        "drift_coefficient_below_convenient_rational": coefficient < convenient_coefficient,
        "constructed_drive_strictly_within_budget": drive_upper < F(.05),
        "positive_uniform_speed_upper_bound": whole_network_speed > 0,
        "positive_rearming_interval_lower_bound": minimum_counted_interval > 0,
        "safe_display_of_rearming_bound": F("0.00396") < minimum_counted_interval,
    }
    values = {"rho_at_zero_liquidity_coordinate": rho0, "initial_h": h0,
              "risk_x_abs": risk_x_abs, "risk_ell_abs": risk_ell_abs,
              "risk_z_abs": risk_z_abs, "boundary_z_abs": boundary_z_abs,
              "oscillatory_speed_A": oscillatory_speed, "omega_min": omega_min,
              "derived_drift_coefficient": coefficient,
              "convenient_drift_coefficient": convenient_coefficient,
              "constructed_drive_upper": drive_upper,
              "whole_network_margin_speed_upper": whole_network_speed,
              "rearming_margin_a": rearm_margin,
              "rearming_counted_interval_lower": minimum_counted_interval}
    result = {
        "schema": "hepta-hcsn-refractory-scope-bounds-v1",
        "source_sha256": {"proof": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                          "table": hashlib.sha256(table_path.read_bytes()).hexdigest(),
                          "inward_proof": hashlib.sha256((ROOT/"theory/inward_bounds.py").read_bytes()).hexdigest()},
        "checks": checks, "pass": bool(all(checks.values())),
        "values": {name: encode(value) for name, value in values.items()},
        "construction": "For any Omega>=32 use x=A/Omega*sin(Omega*t), x0=z0=w0=0 and h0=gR(0,0)-d. Solve h,z,w with prescribed x, then choose v=xdot-internal_margin_drift. Over 0<=t<=4*pi/Omega its magnitude is <=A+.9/Omega<.05. Downward crossings at pi/Omega and 3*pi/Omega have speed exactly -A.",
        "scope": "A deterministic counterexample to a uniform absolute refractory claim under the existing amplitude-only input contract. The positive 2a/M bound is for an added monitoring/rearming rule and does not modify continuous dynamics or messages.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"pass": result["pass"], "display": {name: float(value) for name, value in values.items()}}, indent=2))


if __name__ == "__main__":
    main()
