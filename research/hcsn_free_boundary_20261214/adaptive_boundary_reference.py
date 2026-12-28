"""Two-cell adaptive physical boundary; finite CPU derivative diagnostics."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import solve_ivp

from numpy_contact_reference import CENTER, channels, closed_model, physical, prepare


HERE = Path(__file__).resolve().parent
PROTOCOL_PATH = HERE / "adaptive_boundary_protocol_v1.json"
P = json.loads(PROTOCOL_PATH.read_text())
BASE_THETA = np.array(P["theta"])
BASE_BOUNDARY = closed_model(CENTER)[0]
RELATIVE_INITIAL = np.array(P["initial_margin_recovery_adaptation"])
STEP = 1e-28


def validate_theta(theta):
    theta = np.asarray(theta)
    g = P["parameter_guard"]
    if (np.any(abs(theta[..., 0].real) > g["weight_abs_max"])
        or np.any(theta[..., 1].real < g["adaptation_rate_range"][0])
        or np.any(theta[..., 1].real > g["adaptation_rate_range"][1])
        or np.any(theta[..., 2].real < g["liquidity_amplitude_range"][0])
        or np.any(theta[..., 2].real > g["liquidity_amplitude_range"][1])):
        raise ValueError("adaptive parameter profile")


def boundary(z, theta):
    liquidity = .035+theta[..., 2, None]*np.tanh(z)
    model = closed_model(physical(liquidity))
    return np.log(model[0]/BASE_BOUNDARY)


def observations(state, theta):
    z = state[..., 2::3]
    liquidity = .035+theta[..., 2, None]*np.tanh(z)
    model = prepare(physical(liquidity))
    b = np.log(model[0]/BASE_BOUNDARY)
    x = state[..., 0::3]-b
    values = channels(model, x)
    return liquidity, b, x, values


def field(state, theta):
    validate_theta(theta)
    _, b, x, values = observations(state, theta)
    call, risk = values[..., 2], values[..., 3]
    h, z = state[..., 1::3], state[..., 2::3]
    u = np.stack((np.zeros_like(b[..., 0]), theta[..., 0]*b[..., 0]/.001), -1)
    a_dot = -(1+.25*call/(1+call))*(x-.05)-1.62*risk+h+u
    h_dot = .03*(1.62*risk-h)
    z_dot = theta[..., 1, None]*(2*x-z)
    return np.stack((a_dot, h_dot, z_dot), -1).reshape(state.shape)


def initial(theta, policy):
    theta = np.asarray(theta)
    state = RELATIVE_INITIAL.astype(np.result_type(theta, float)).copy()
    origin = BASE_THETA if policy == "fixed_a" else theta
    state[0::3] += boundary(state[2::3], origin)
    return state


def local_jacobian(state, theta):
    sy = np.broadcast_to(state, (9, 6)).astype(complex).copy()
    st = np.broadcast_to(theta, (9, 3)).astype(complex).copy()
    sy[np.arange(6), np.arange(6)] += 1j*STEP
    st[6+np.arange(3), np.arange(3)] += 1j*STEP
    values = field(sy, st)
    derivatives = (values.imag/STEP).T
    return values[0].real, derivatives[:, :6], derivatives[:, 6:]


def rk4_step(state, theta, dt, with_jacobian):
    if not with_jacobian:
        k1 = field(state, theta)
        k2 = field(state+dt*k1/2, theta)
        k3 = field(state+dt*k2/2, theta)
        k4 = field(state+dt*k3, theta)
        return state+dt*(k1+2*k2+2*k3+k4)/6, None, None
    eye = np.eye(6)
    k1, j1, p1 = local_jacobian(state, theta)
    k2, j2, p2 = local_jacobian(state+dt*k1/2, theta)
    j2, p2 = j2@(eye+dt*j1/2), p2+j2@(dt*p1/2)
    k3, j3, p3 = local_jacobian(state+dt*k2/2, theta)
    j3, p3 = j3@(eye+dt*j2/2), p3+j3@(dt*p2/2)
    k4, j4, p4 = local_jacobian(state+dt*k3, theta)
    j4, p4 = j4@(eye+dt*j3), p4+j4@(dt*p3)
    return (state+dt*(k1+2*k2+2*k3+k4)/6,
            eye+dt*(j1+2*j2+2*j3+j4)/6,
            dt*(p1+2*p2+2*p3+p4)/6)


def integrate(theta, policy, derivatives=False):
    state = initial(theta, policy)
    trajectory, jacobians = [state.copy()], []
    dt = P["duration"]/P["rk4_steps"]
    for _ in range(P["rk4_steps"]):
        state, j, p = rk4_step(state, theta, dt, derivatives)
        trajectory.append(state.copy())
        if derivatives:
            jacobians.append((j, p))
    return np.array(trajectory), jacobians


def loss(state):
    error = state-np.array(P["terminal_target"])
    weights = np.array(P["terminal_weights"])
    return .5*np.sum(weights*error*error), weights*error


def gradient_diagnostic(policy):
    trajectory, jacobians = integrate(BASE_THETA, policy, True)
    value, terminal_gradient = loss(trajectory[-1])
    initial_jacobian = np.column_stack([
        initial(BASE_THETA+1j*STEP*np.eye(3)[i], policy).imag/STEP for i in range(3)])
    sensitivity = initial_jacobian.copy()
    for j, p in jacobians:
        sensitivity = j@sensitivity+p
    forward_gradient = terminal_gradient@sensitivity
    adjoint, reverse_gradient = terminal_gradient.copy(), np.zeros(3)
    for j, p in reversed(jacobians):
        reverse_gradient += p.T@adjoint
        adjoint = j.T@adjoint
    reverse_gradient += initial_jacobian.T@adjoint
    fd, perturbations = [], []
    for i, step in enumerate(P["parameter_fd_steps"]):
        offset = np.eye(3)[i]*step
        plus = loss(integrate(BASE_THETA+offset, policy)[0][-1])[0]
        minus = loss(integrate(BASE_THETA-offset, policy)[0][-1])[0]
        fd.append((plus-minus)/(2*step))
        perturbations.append({"coordinate": i, "step": step, "plus_loss": plus, "minus_loss": minus})
    liquidity, b, x, features = observations(trajectory, BASE_THETA)
    return {"policy": policy, "loss": value, "reverse_gradient": reverse_gradient.tolist(),
        "forward_gradient": forward_gradient.tolist(), "finite_difference_gradient": fd,
        "max_reverse_fd_error": float(np.max(abs(reverse_gradient-fd))),
        "max_forward_reverse_error": float(np.max(abs(reverse_gradient-forward_gradient))),
        "perturbations": perturbations, "trajectory": trajectory.tolist(),
        "boundary_messages": b.tolist(), "liquidity": liquidity.tolist(), "margins": x.tolist(),
        "initial_jacobian": initial_jacobian.tolist(),
        "margin_bounds": [float(x.min()), float(x.max())],
        "boundary_change": np.ptp(b, axis=0).tolist(),
        "sampled_margin_sign_changes": np.sum(np.diff(x > 0, axis=0), axis=0).tolist(),
        "finite": bool(np.all(np.isfinite(features)))}, trajectory


def relative_field(_, state, theta, omit_transport=False):
    absolute = state.copy()
    absolute[0::3] += boundary(state[2::3], theta)
    result = field(absolute, theta)
    if not omit_transport:
        z = state[2::3]
        liquidity = .035+theta[2]*np.tanh(z)
        value = closed_model(physical(liquidity))[0]
        derivative = closed_model(physical(liquidity+1j*STEP))[0].imag/STEP
        result[0::3] -= derivative/value*theta[2]/np.cosh(z)**2*result[2::3]
    return result


def independent_boundary(liquidity):
    r, delta, tax, coupon, principal, sigma, _, maturity = map(mp.mpf, CENTER)
    s2, rate = sigma*sigma, r+liquidity
    a = (r-delta-s2/2)/s2
    z, h = mp.sqrt(a*a+2*r/s2), mp.sqrt(a*a+2*rate/s2)
    scale = sigma*mp.sqrt(maturity)
    gamma = z+a
    eta = 2*r/(s2*gamma)
    p, w = principal/maturity, coupon/(maturity*rate)
    d = mp.exp(-rate*maturity)*(p-w)
    flow = coupon-mp.expm1(-rate*maturity)*(p-w)
    eflow = (1-tax)*coupon-mp.expm1(-rate*maturity)*(p-w)
    cdf = lambda t: mp.erfc(-t/mp.sqrt(2))/2

    def tail(root, y):
        def part(endpoint):
            def integrand(t):
                at = -root+t*(root+endpoint)
                return (scale*mp.exp(-(at*scale)**2/2)/mp.sqrt(2*mp.pi)
                        +at*scale*scale*cdf(-root*scale)*mp.exp((root-at)*(root+at)*scale*scale/2))
            return mp.quad(integrand, [0, 1])
        return part(y)+part(-y)
    ur, tr, uq, tq = tail(z, a), tail(z, h), tail(h, a), tail(h, h)
    recovery = (flow/(h-a)+d*uq+w*tq)/(s2*(1+h+a)/2+tq/maturity)
    return (eflow/eta+d*ur+(w-recovery/maturity)*tr)*2/(s2*(gamma+1))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    source_paths = [Path(__file__), PROTOCOL_PATH, HERE/"numpy_contact_reference.py",
                    HERE/"fixed_point_contact_v1.json"]
    sources = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths}
    reference = json.loads((HERE/"fixed_point_contact_v1.json").read_text())
    model = prepare(CENTER)
    scale = .08**np.arange(17)
    call = model[-2]*scale
    risk = -model[-1]/model[3]*scale
    risk[0] += 1
    coefficient_error = max(np.max(abs(call-reference["channels"]["call_positive"]["float_coefficients"])),
                            np.max(abs(risk-reference["channels"]["risk_positive"]["float_coefficients"])))
    mp.mp.dps = P["boundary_reference"]["precision_decimal_digits"]
    boundary_rows = []
    for liquidity in P["boundary_reference"]["liquidity_points"]:
        value = closed_model(physical(liquidity))[0]
        derivative = closed_model(physical(liquidity+1j*STEP))[0].imag/STEP
        exact = independent_boundary(mp.mpf(liquidity))
        exact_derivative = mp.diff(independent_boundary, mp.mpf(liquidity))
        boundary_rows.append({"liquidity": liquidity, "boundary": float(value),
            "complex_step_derivative": float(derivative), "reference_boundary": str(exact),
            "reference_derivative": str(exact_derivative),
            "value_error": float(abs(value-float(exact))),
            "derivative_error": float(abs(derivative-float(exact_derivative)))})
    diagnostics = []
    trajectories = []
    for policy in P["initial_policies"]:
        diagnostic, trajectory = gradient_diagnostic(policy)
        diagnostics.append(diagnostic)
        trajectories.append(trajectory)
    options = P["reference_solver"]
    reference_options = {k: options[k] for k in ("method", "rtol", "atol")}
    relative = solve_ivp(lambda t, s: relative_field(t, s, BASE_THETA),
                         (0, P["duration"]), RELATIVE_INITIAL, **reference_options)
    wrong = solve_ivp(lambda t, s: relative_field(t, s, BASE_THETA, True),
                      (0, P["duration"]), RELATIVE_INITIAL, **reference_options)
    converted = relative.y[:, -1].copy()
    converted[0::3] += boundary(converted[2::3], BASE_THETA)
    wrong_converted = wrong.y[:, -1].copy()
    wrong_converted[0::3] += boundary(wrong_converted[2::3], BASE_THETA)
    coordinate_error = float(np.max(abs(converted-trajectories[0][-1])))
    omitted_error = float(np.max(abs(wrong_converted-trajectories[0][-1])))
    shape_values = channels(prepare(physical(np.array([.0346, .0354]))), np.array([.02, .02]))[:, 2:]
    shape_change = float(np.max(abs(shape_values[1]-shape_values[0])))
    policy_difference = float(np.linalg.norm(np.array(diagnostics[0]["reverse_gradient"])
                                             -diagnostics[1]["reverse_gradient"]))
    budgets = P["budgets"]
    checks = {
        "frozen_center_scaled_coefficients": bool(coefficient_error < budgets["center_scaled_coefficient_atol"]),
        "independent_boundary_values": all(row["value_error"] < budgets["boundary_reference_atol"] for row in boundary_rows),
        "independent_boundary_derivatives": all(row["derivative_error"] < budgets["boundary_derivative_atol"] for row in boundary_rows),
        "finite_profile_trajectories": all(row["finite"] for row in diagnostics),
        "reverse_gradient_vs_full_reintegration": all(np.allclose(row["reverse_gradient"], row["finite_difference_gradient"], atol=budgets["gradient_atol"], rtol=budgets["gradient_rtol"]) for row in diagnostics),
        "forward_vs_reverse": all(row["max_forward_reverse_error"] < budgets["forward_adjoint_atol"] for row in diagnostics),
        "independent_relative_coordinate": bool(relative.success and coordinate_error < budgets["coordinate_atol"]),
        "omitting_transport_is_detectable": bool(wrong.success and omitted_error > budgets["wrong_transport_min_error"]),
        "actual_boundary_changes": min(diagnostics[0]["boundary_change"]) > budgets["actual_boundary_change_min"],
        "normalized_shape_changes": shape_change > budgets["shape_change_min"],
        "same_base_state_different_initial_parameter_policy": bool(np.array_equal(trajectories[0], trajectories[1]) and policy_difference > budgets["initial_policy_gradient_difference_min"])
    }
    output = {"schema": "hcsn-adaptive-boundary-finite-diagnostic-v1", "status": "pass" if all(checks.values()) else "fail",
        "scope": P["scope"], "checks": checks, "protocol": P, "sources": sources,
        "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mp.__version__, "torch_used": False},
        "center_scaled_coefficient_error": float(coefficient_error), "boundary_reference": boundary_rows,
        "diagnostics": diagnostics, "relative_reference_terminal_absolute": converted.tolist(),
        "coordinate_error": coordinate_error, "omitted_transport_error": omitted_error,
        "normalized_shape_change_at_fixed_margin": shape_change, "initial_policy_gradient_difference": policy_difference,
        "single_run_seconds": time.perf_counter()-started,
        "excluded_claims": ["whole-path domain certificate", "global stability or sustained spiking", "training quality", "speed or energy superiority", "full HX time-dependent pricing solution", "FP32 or native HIA qualification"]}
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": output["status"], "checks": checks, "coordinate_error": coordinate_error, "omitted_transport_error": omitted_error, "seconds": output["single_run_seconds"]}))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
