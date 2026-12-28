"""Exact rational bounds for additive confinement of the frozen HX field.

The proof arithmetic reads the coefficient table, not earlier bound receipts.
Binary64 coefficients are interpreted as exact rationals. Decimal output is
display only. This proves properties of the specified real-valued vector field;
the floating-point integrator is checked separately.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from math import comb
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TABLE_SHA = "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"
FIELD_SHA = "807a07ecba6341ea4f05884ead447e5e44b7fa2ce6f5d3aa3c1ec502f3c7e903"


def encode(value):
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator),
            "display_only": float(value)}


def bernstein(power):
    degree = len(power) - 1
    return [sum((power[k] * F(comb(i, k), comb(degree, k))
                 for k in range(i + 1)), F(0))
            for i in range(degree + 1)]


def tensor_bound(rows):
    """Chebyshev t in [-1,1], Bernstein u in [0,1]."""
    control = [bernstein(row) for row in rows]
    variation = sum((max(map(abs, row)) for row in control[1:]), F(0))
    return min(control[0]) - variation, max(control[0]) + variation


def smoothstep(value):
    if value <= 0:
        return F(0)
    if value >= 1:
        return F(1)
    return value * value * (3 - 2 * value)


def derive():
    table_path = ROOT / "reference/liquidity_field_table_v1.json"
    field_path = ROOT / "reference/liquidity_field.py"
    raw = table_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLE_SHA:
        raise ValueError("frozen table identity changed")
    if hashlib.sha256(field_path.read_bytes()).hexdigest() != FIELD_SHA:
        raise ValueError("field interpretation changed")
    table = json.loads(raw)
    if (table["schema"] != "hcsn-liquidity-field-table-v1"
            or table["coefficient_shape"] != [7, 64]
            or table["columns"] != {"b": [0, 1], "rho": [1, 2],
                                    "P": [2, 33], "Q": [33, 64]}):
        raise ValueError("table shape or column convention changed")
    c = [[F(v) for v in row] for row in table["chebyshev_coefficients"]]
    low, high = map(F, table["margin_bounds"])
    ell_low, ell_high = map(F, table["liquidity_bounds"])
    mid, half, scale = map(F, (table["liquidity_mid"],
                              table["liquidity_half"], table["state_scale"]))
    core_low, core_high = F(-.12), F(.20)
    # Widths match storing the two Python/binary64 endpoint subtractions.
    width_low = F(float(core_low - low))
    width_high = F(float(high - core_high))
    gain, rest, call_gain, epsilon = map(F, (1.62, .05, .25, .03))
    amplitude, rate_min, rate_max = map(F, (.00049, .3, 1.2))
    row_weight, external, message_scale, strength = map(F, (.5, .05, .001, 4.0))
    t_low, t_high = (ell_low - mid) / half, (ell_high - mid) / half

    b_radius = sum((abs(row[0]) for row in c[1:]), F(0))
    b_low, b_high = c[0][0] - b_radius, c[0][0] + b_radius
    b_derivative_radius = sum((j*j*abs(c[j][0]) for j in range(2, 7)), F(0))
    b_ell_low = (c[1][0] - b_derivative_radius) / half
    b_ell_high = (c[1][0] + b_derivative_radius) / half
    rho_radius = sum((abs(row[1]) for row in c[1:]), F(0))
    rho_low, rho_high = c[0][1] - rho_radius, c[0][1] + rho_radius

    p_rows = [row[2:33] for row in c]
    p_low, p_high = tensor_bound(p_rows)
    # A_x=x*(2P+u P'), u=x/scale; this factor also proves A_x>=0.
    ax_factor_low, ax_factor_high = tensor_bound(
        [[(k+2)*value for k, value in enumerate(row)] for row in p_rows])
    a_high = high * high * p_high
    ax_high = high * ax_factor_high
    p_ell_abs = sum((j*j*max(map(abs, bernstein(p_rows[j])))
                     for j in range(1, 7)), F(0)) / half
    a_ell_abs = high*high*p_ell_abs
    # At an equilibrium z=2x; this is a TOTAL derivative, unlike f_x below.
    equilibrium_ax_factor_low = ax_factor_low - 2*amplitude*high*p_ell_abs
    equilibrium_ax_high = ax_high + 2*amplitude*a_ell_abs
    risk_rows = []
    for j, row in enumerate(c):
        risk_rows.append([(F(1) if j == 0 else F(0)) - row[1],
                          -scale*row[1]]
                         + [scale*scale*v for v in row[33:64]])
    rp_low, rp_high = tensor_bound(risk_rows)
    rxp_low, rxp_high = tensor_bound(
        [[k*row[k]/scale for k in range(1, len(row))] for row in risk_rows])
    # For -1<=x<=0, 1/3<exp(x)<=1; e<3 follows from its factorial series.
    rn_low, rn_high = 1-rho_high, 1-rho_low/3
    r_low, r_high = min(rn_low, rp_low), max(rn_high, rp_high)
    rx_low, rx_high = min(-rho_high, rxp_low), max(-rho_low/3, rxp_high)

    b_abs = max(abs(b_low), abs(b_high))
    bz_abs = amplitude * max(abs(b_ell_low), abs(b_ell_high))
    input_abs = external + row_weight*b_abs/message_scale
    transport_abs = bz_abs*rate_max*2*(high-low)
    force_low = strength*smoothstep((core_low-low)/width_low)
    force_high = -strength*smoothstep((high-core_high)/width_high)
    face_low = rest-low-gain*rn_high-input_abs-transport_abs+force_low
    face_high = -(high-rest)-gain*rp_low+gain+input_abs+transport_abs+force_high
    # S'(t)=6t(1-t)<=3/2; the lower and upper transition strips are disjoint.
    force_slope_abs = F(3, 2)*strength/min(width_low, width_high)
    k_high = 1 + call_gain*a_high/(1+a_high)
    kx_high = call_gain*ax_high
    # R_x<0 contributes a nonnegative term to f_x and need not be subtracted.
    diagonal_decay = k_high + (high-rest)*kx_high + 2*rate_max*bz_abs + force_slope_abs
    euler_step = min(1/diagonal_decay, 1/epsilon, 1/rate_max)
    equilibrium_slope_low = 1-rest*call_gain*equilibrium_ax_high
    checks = {
        "domain_and_core_order": low < core_low < 0 < rest < core_high < high,
        "actual_table_coordinates_covered": -1 <= t_low <= t_high <= 1 and high/scale <= 1,
        "amplitude_stays_inside_liquidity_axis": mid-amplitude > ell_low and mid+amplitude < ell_high,
        "boundary_derivative_positive": b_ell_low > 0,
        "rho_between_zero_and_one": 0 < rho_low <= rho_high < 1,
        "positive_call_factor": p_low > 0,
        "call_increases_on_positive_domain": ax_factor_low > 0,
        "equilibrium_call_increases_with_z_equal_2x": equilibrium_ax_factor_low > 0,
        "positive_risk_between_zero_and_one": 0 < rp_low <= rp_high < 1,
        "negative_risk_between_zero_and_one": 0 < rn_low <= rn_high < 1,
        "risk_strictly_decreasing": rx_high < 0,
        "lower_face_strictly_inward": face_low > 0,
        "upper_face_strictly_inward": face_high < 0,
        "force_opposes_outward_motion": force_low > 0 and force_high < 0,
        "declared_ssprk3_step_admitted": F(1, 128) <= euler_step,
        "constant_input_equilibrium_map_increasing": equilibrium_slope_low > 0,
        "previous_cycle_margin_enclosure_inside_core": core_low < F(-.094562) < F(.174026) < core_high,
    }
    values = {
        "b_lower": b_low, "b_upper": b_high,
        "b_ell_lower": b_ell_low, "b_ell_upper": b_ell_high,
        "rho_lower": rho_low, "rho_upper": rho_high,
        "P_lower": p_low, "P_upper": p_high,
        "A_upper": a_high, "Ax_factor_lower": ax_factor_low,
        "Ax_factor_upper": ax_factor_high, "Ax_upper": ax_high,
        "P_ell_abs": p_ell_abs, "A_ell_abs": a_ell_abs,
        "equilibrium_Ax_factor_lower": equilibrium_ax_factor_low,
        "equilibrium_Ax_total_upper": equilibrium_ax_high,
        "positive_R_lower": rp_low, "positive_R_upper": rp_high,
        "negative_R_lower": rn_low, "negative_R_upper": rn_high,
        "R_lower": r_low, "R_upper": r_high, "Rx_lower": rx_low, "Rx_upper": rx_high,
        "boundary_z_abs": bz_abs, "input_abs": input_abs, "transport_abs": transport_abs,
        "force_lower_face": force_low, "force_upper_face": force_high,
        "lower_face_xdot_lower": face_low, "upper_face_xdot_upper": face_high,
        "force_slope_abs": force_slope_abs, "K_upper": k_high, "Kx_upper": kx_high,
        "margin_diagonal_decay": diagonal_decay, "forward_euler_step_max": euler_step,
        "lower_uniform_barrier": face_low/diagonal_decay,
        "upper_uniform_barrier": -face_high/diagonal_decay,
        "constant_input_equilibrium_slope_lower": equilibrium_slope_low,
    }
    return {"schema": "hepta-hcsn-additive-confinement-bounds-v2",
            "status": "pass" if all(checks.values()) else "inconclusive",
            "source_sha256": {"table": TABLE_SHA, "field": FIELD_SHA,
                               "proof_script": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
            "contract": {"margin": [-1., .3], "core": [-.12, .20],
                         "recovery": [0., 1.62], "adaptation": [-2., .6],
                         "row_weight_l1_max": .5, "external_abs_max": .05,
                         "eta": [.3, 1.2], "amplitude_abs_max": .00049,
                         "message_scale": .001, "force_strength": 4.,
                         "ssprk3_step": encode(F(1, 128)),
                         "lower_width": encode(width_low), "upper_width": encode(width_high),
                         "force": "4*S((core_low-x)/lower_width)-4*S((x-core_high)/upper_width)",
                         "smoothstep": "0 for t<=0; 3t^2-2t^3 for 0<t<1; 1 for t>=1"},
            "checks": checks, "bounds": {name: encode(value) for name, value in values.items()},
            "proof_arithmetic": "Python integers and Fraction; exact Chebyshev/Bernstein coefficient bounds. No sampling or transcendental function evaluation in inequalities.",
            "dynamical_conclusions": ["compact forward invariant rectangular state domain",
                "strict margin face inequalities and time-uniform comparison barriers",
                "finite-time C1 parameter/initial-state flow for C1 inputs",
                "forward Euler and SSPRK convex-combination invariance under stated step bound in exact arithmetic",
                "unchanged trajectories, periods and local return maps for the SAME base field contained strictly in the force-free core"],
            "remaining_scope": ["uniform approximation error to the original finance kernel",
                "floating-point solver enclosure", "all-network convergence or sustained oscillation",
                "long-time gradient lower bound", "automatic transfer of a cycle proof between different base fields"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("inward_bounds_v2.json"))
    args = parser.parse_args()
    result = derive()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": result["status"], "checks": result["checks"],
                      "bounds_display_only": {k: v["display_only"] for k, v in result["bounds"].items()}}, indent=2))
    if result["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
