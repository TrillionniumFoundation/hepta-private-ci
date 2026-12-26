"""Exact static bounds for a conditional fixed-cycle a posteriori test.

This does not integrate a trajectory. In particular, the conditional event,
center-return and variational-enclosure hypotheses are NOT checked here.
The sole orbit candidate is the previously frozen far/large clean-field orbit.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from math import comb
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encode(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_only": float(value)}


def bernstein(row):
    n = len(row)-1
    return [sum((row[j]*F(comb(k, j), comb(n, j)) for j in range(k+1)), F(0))
            for k in range(n+1)]


def tensor_bound(rows):
    control = [bernstein(row) for row in rows]
    remainder = sum((max(map(abs, row)) for row in control[1:]), F(0))
    return min(control[0])-remainder, max(control[0])+remainder


def dx_rows(rows, scale, order):
    result = rows
    for _ in range(order):
        result = [[j*row[j]/scale for j in range(1, len(row))] for row in result]
    return result


def chebyshev_derivative_max(degree, order):
    if degree < order:
        return F(0)
    if order == 0:
        return F(1)
    answer = F(degree*degree)
    for j in range(1, order):
        answer *= F(degree*degree-j*j, 2*j+1)
    return answer


def ell_abs(rows, half, order):
    return sum((chebyshev_derivative_max(j, order)*max(map(abs, bernstein(row)))
                for j, row in enumerate(rows)), F(0))/half**order


def smoothstep(value):
    if value <= 0:
        return F(0)
    if value >= 1:
        return F(1)
    return value*value*(3-2*value)


def exp_upper(value, degree):
    if not 0 <= value < degree+2:
        raise ValueError("Taylor tail contract")
    term, total = F(1), F(1)
    for j in range(1, degree+1):
        term *= value/j
        total += term
    following = term*value/(degree+1)
    return total+following/(1-value/(degree+2))


def power_two_above(value):
    result, exponent = F(1), 0
    while result < value:
        result *= 2
        exponent += 1
    return result, exponent


def power_two_below(value):
    result, exponent = F(1), 0
    while result > value:
        result /= 2
        exponent -= 1
    return result, exponent


def derive(protocol):
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen source changed: "+name)
    table = json.loads((ROOT/"reference/liquidity_field_table_v1.json").read_text())
    c = [[F(v) for v in row] for row in table["chebyshev_coefficients"]]
    low, high = map(F, table["margin_bounds"])
    half, scale = map(F, (table["liquidity_half"], table["state_scale"]))
    neural_gain, rest, call_gain, eps = map(F, (1.62, .05, .25, .03))
    gain, eta, amplitude, ratio, drive = [F(protocol["parameters"][name])
        for name in ("gain", "eta", "amplitude", "kappa", "constant_drive")]
    wx, wh, wz, wq = map(F, protocol["coordinate_weights_rational"])
    if not (wx == wq == 1 and wz == 2 and ratio == 2 and gain > 0 and amplitude > 0):
        raise ValueError("fixed-coordinate derivation contract")
    alpha = eta*ratio
    core_low, core_high = F(-.12), F(.2)
    width_low = F(float(core_low-low))
    width_high = F(float(high-core_high))
    span, max_x_rest = high-low, max(abs(low-rest), abs(high-rest))

    p_rows = [row[2:33] for row in c]
    p_low, p_high = tensor_bound(p_rows)
    ax_rows = [[(j+2)*v for j, v in enumerate(row)] for row in p_rows]
    ax_factor_low, ax_factor_high = tensor_bound(ax_rows)
    axx_rows = [[(j+2)*(j+1)*v for j, v in enumerate(row)] for row in p_rows]
    a = high**2*p_high
    ax = high*ax_factor_high
    axx = max(map(abs, tensor_bound(axx_rows)))
    aell = high**2*ell_abs(p_rows, half, 1)
    axell = high*ell_abs(ax_rows, half, 1)
    aellell = high**2*ell_abs(p_rows, half, 2)
    az = amplitude*aell
    axz = amplitude*axell
    # |tanh'|<=1, |tanh''|<=4/5, |tanh'''|<=2 on the real line.
    azz = amplitude**2*aellell+F(4, 5)*amplitude*aell
    k = 1+call_gain*a/(1+a)
    kx, kz = call_gain*ax, call_gain*az
    kxx = call_gain*axx+2*call_gain*ax**2
    kxz = call_gain*axz+2*call_gain*ax*az
    kzz = call_gain*azz+2*call_gain*az**2

    rho_rows = [[row[1]] for row in c]
    rho_low, rho_high = tensor_bound(rho_rows)
    rho_ell = ell_abs(rho_rows, half, 1)
    rho_ellell = ell_abs(rho_rows, half, 2)
    risk_rows = [[(F(1) if j == 0 else F(0))-row[1], -scale*row[1]]
                 +[scale**2*v for v in row[33:64]] for j, row in enumerate(c)]
    rp_low, rp_high = tensor_bound(risk_rows)
    rxp = tensor_bound(dx_rows(risk_rows, scale, 1))
    rxxp = tensor_bound(dx_rows(risk_rows, scale, 2))
    risk = max(1-rho_low/3, rp_high)
    rx = max(rho_high, *map(abs, rxp))
    rxx = max(rho_high, *map(abs, rxxp))
    rell = max(rho_ell, ell_abs(risk_rows, half, 1))
    rxell = max(rho_ell, ell_abs(dx_rows(risk_rows, scale, 1), half, 1))
    rellell = max(rho_ellell, ell_abs(risk_rows, half, 2))
    rz = amplitude*rell
    rxz = amplitude*rxell
    rzz = amplitude**2*rellell+F(4, 5)*amplitude*rell

    boundary_rows = [[row[0]] for row in c]
    beta1 = ell_abs(boundary_rows, half, 1)
    beta2 = ell_abs(boundary_rows, half, 2)
    beta3 = ell_abs(boundary_rows, half, 3)
    beta1_low = (c[1][0]-sum((j*j*abs(c[j][0]) for j in range(2, len(c))), F(0)))/half
    bz = amplitude*beta1
    bzz = amplitude**2*beta2+F(4, 5)*amplitude*beta1
    bzzz = amplitude**3*beta3+F(12, 5)*amplitude**2*beta2+2*amplitude*beta1

    # x,z derivatives in q=z-w/2 coordinates; coupling contributes only gain*q.
    force_slope = 6/min(width_low, width_high)
    force_second = 24/min(width_low, width_high)**2
    # Positive correction only for 0<x<rest. There x(rest-x)<=rest^2/4.
    diagonal_upper = -1+neural_gain*rx+call_gain*ax_factor_high*rest**2/4
    diagonal_abs = k+(high-rest)*kx+neural_gain*rx+2*eta*bz+force_slope
    xz = (high-rest)*kz+neural_gain*rz+2*eta*span*bzz+eta*bz
    # |x-rest| multiplying derivatives of K is <=high-rest: K derivatives vanish for x<0.
    fxx = 2*kx+(high-rest)*kxx+neural_gain*rxx+force_second
    fxz = kz+(high-rest)*kxz+neural_gain*rxz+2*eta*bzz
    fzz = (high-rest)*kzz+neural_gain*rzz+2*eta*span*bzzz+2*eta*bzz
    mu_rows = [diagonal_upper+wh+xz*wz+gain*wq,
               -eps+eps*neural_gain*(rx+rz*wz)/wh,
               -eta+2*eta/wz, -alpha+alpha/wq]
    norm_rows = [diagonal_abs+wh+xz*wz+gain*wq,
                 eps+eps*neural_gain*(rx+rz*wz)/wh,
                 eta+2*eta/wz, alpha+alpha/wq]
    mu = max(mu_rows)
    jacobian_norm = max(norm_rows)
    hessian_rows = [fxx+2*wz*fxz+wz*wz*fzz,
                    eps*neural_gain*(rxx+2*wz*rxz+wz*wz*rzz)/wh, F(0), F(0)]
    hessian = max(hessian_rows)
    velocity_rows = [k*max_x_rest+neural_gain*risk+neural_gain+abs(drive)
                     +gain*max(abs(low), abs(high))+2*eta*span*bz+4,
                     eps*neural_gain/wh, 2*eta*span/wz, alpha*span/wq]
    velocity = max(velocity_rows)

    # Fixed q box is positively invariant: q'=alpha(x-q). The original x
    # proof has ample room; explicitly recheck the fixed smaller input here.
    input_abs = abs(drive)+gain*max(abs(low), abs(high))
    lower_force = 4*smoothstep((core_low-low)/width_low)
    upper_force = -4*smoothstep((high-core_high)/width_high)
    lower_face = rest-low-neural_gain*(1-rho_low/3)-input_abs-2*eta*span*bz+lower_force
    upper_face = -(high-rest)-neural_gain*rp_low+neural_gain+input_abs+2*eta*span*bz+upper_force

    # Rounded-up powers are exact rational choices, not floating estimates.
    mu_simple = F(5, 8)
    L, L_power = power_two_above(jacobian_norm)
    H, H_power = power_two_above(hessian)
    V, V_power = power_two_above(velocity)
    if not 0 < mu <= mu_simple:
        raise ValueError("predeclared simple logarithmic-norm bound was not met")
    T = F(protocol["maximum_return_time_rational"])
    nu = F(protocol["conditional_minimum_downward_speed_rational"])
    Mhat = F(protocol["conditional_approximate_variational_path_norm_max_rational"])
    q0 = F(protocol["conditional_point_return_derivative_norm_max_rational"])
    curvature = F(protocol["return_ball_curvature_budget_rational"])
    exp_exact_upper = exp_upper(mu_simple*T, protocol["exponential_taylor_degree"])
    E, E_power = power_two_above(exp_exact_upper)
    Q = 1+V/nu
    LP = Q*E**2*(H/mu_simple+2*L/nu+L*V/nu**2)
    radius, radius_power = power_two_below(curvature/LP)
    contraction = q0+LP*radius
    residual_budget = (1-contraction)*radius
    # Split center residual allowance: half numerical closure, half flow error
    # plus event-time correction. Q includes the event projection magnitude.
    nominal_closure_budget = residual_budget/2
    B = (E-1)/mu_simple
    state_defect_budget = residual_budget/(2*Q*B)
    # Conservative point-variational error at fixed time, assuming the
    # independently enclosed approximate variational path has norm <= Mhat.
    I = T*E/mu_simple
    variational_defect_budget = F(1, 256)/(Q*B)
    induced_variational_error = H*Mhat*I*state_defect_budget
    point_variational_error_budget = B*variational_defect_budget+induced_variational_error
    state_defect_pow, state_defect_power = power_two_below(state_defect_budget)
    closure_pow, closure_power = power_two_below(nominal_closure_budget)

    checks = {
        "same_fixed_family": gain == F(.1) and eta == F(.7) and amplitude == F(.0004) and ratio == 2,
        "same_frozen_drive": drive == F(-.005000000000000001),
        "table_domain_coordinates": high/scale <= 1 and high > 0 and low == -1,
        "call_nonnegative_increasing": p_low > 0 and ax_factor_low > 0,
        "risk_positive_below_one": 0 < rho_low < rho_high < 1 and 0 < rp_low <= rp_high < 1,
        "positive_boundary_slope": beta1_low > 0,
        "fixed_transformed_box_inward": lower_face > 0 and upper_face < 0,
        "weighted_logarithmic_norm_below_five_eighths": mu <= mu_simple,
        "jacobian_norm_power_enclosure": jacobian_norm <= L,
        "jacobian_lipschitz_power_enclosure": hessian <= H,
        "velocity_power_enclosure": velocity <= V,
        "exponential_power_enclosure": exp_exact_upper < E,
        "conditional_ball_contraction": contraction <= F(1, 2),
        "conditional_center_allowance_positive": residual_budget > 0,
    }
    bounds = {
        "R_abs": risk, "Rx_abs": rx, "Rz_abs": rz, "Rxx_abs": rxx,
        "Rxz_abs": rxz, "Rzz_abs": rzz,
        "A_abs": a, "Ax_abs": ax, "Az_abs": az, "Axx_abs": axx,
        "Axz_abs": axz, "Azz_abs": azz,
        "boundary_z_abs": bz, "boundary_zz_abs": bzz, "boundary_zzz_abs": bzzz,
        "x_diagonal_upper": diagonal_upper, "x_z_abs": xz,
        "lower_x_face": lower_face, "upper_x_face": upper_face,
        "mu_weighted_inf_exact_bound": mu, "mu_simple": mu_simple,
        "jacobian_norm_exact_bound": jacobian_norm, "jacobian_norm_simple": L,
        "jacobian_lipschitz_exact_bound": hessian, "jacobian_lipschitz_simple": H,
        "velocity_exact_bound": velocity, "velocity_simple": V,
        "time_max": T, "exp_mu_T_upper_power": E, "event_projector_norm_bound": Q,
        "return_derivative_lipschitz_bound_conditional": LP,
        "section_ball_radius_conditional": radius,
        "return_contraction_conditional": contraction,
        "center_residual_budget_conditional": residual_budget,
        "approximate_closure_budget_conditional": nominal_closure_budget,
        "uniform_state_defect_budget_conditional": state_defect_budget,
        "uniform_state_defect_budget_power": state_defect_pow,
        "approximate_closure_budget_power": closure_pow,
        "uniform_variational_defect_budget_conditional": variational_defect_budget,
        "induced_variational_error_from_state_defect_conditional": induced_variational_error,
        "point_variational_error_budget_conditional": point_variational_error_budget,
        "state_error_amplification": B,
    }
    return {
        "schema": "hcsn-fixed-cycle-posteriori-bounds-v1",
        "static_checks_pass": all(checks.values()), "checks": checks,
        "source_sha256": protocol["source_sha256"],
        "proof_sha256": sha(__file__), "protocol_sha256": sha(HERE/"causal_return_bounds_protocol_v1.json"),
        "bounds": {name: encode(value) for name, value in bounds.items()},
        "weighted_logarithmic_norm_rows": [encode(v) for v in mu_rows],
        "powers_two": {"L": L_power, "H": H_power, "V": V_power, "E": E_power,
                       "radius": radius_power, "state_defect_budget": state_defect_power,
                       "closure_budget": closure_power},
        "strict_conclusions": ["global weighted logarithmic norm upper bound for the fixed clean mathematical field",
            "global Jacobian Lipschitz and velocity bounds in the fixed transformed box",
            "conditional sufficient return-map radii and a posteriori error budgets"],
        "not_proven": ["the conditional common return window and transverse-event denominator",
            "whole-trajectory high-precision state and variational defect enclosures",
            "certified center residual or point return derivative enclosure",
            "periodic orbit existence or local attraction",
            "identity of the exact-inverse flow and the finite-Newton binary64 program"],
        "interval_trajectory_computed": False,
        "periodic_orbit_existence_proven": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh output required")
    protocol = json.loads((HERE/"causal_return_bounds_protocol_v1.json").read_text())
    result = derive(protocol)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"static_checks_pass": result["static_checks_pass"],
                     "bounds_display_only": {k: v["display_only"] for k, v in result["bounds"].items()},
                     "powers_two": result["powers_two"],
                     "periodic_orbit_existence_proven": False}, indent=2))
    if not result["static_checks_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
