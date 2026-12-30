"""Frozen finite CPU qualification; no training, Torch or cloud execution."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np
import scipy
import adaptive_boundary_reference as old_short
from adaptive_cycle_reference import quadrature_channels
from numpy_contact_reference import CENTER, closed_model, physical
from liquidity_field_strict import prepare_numpy, condition_numpy, evaluate_numpy

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE/"liquidity_field_protocol_v1.json"
P = json.loads(PROTOCOL.read_text())
CS = P["qualification"]["complex_step"]
B0 = closed_model(CENTER)[0]


def reference(liquidity, coordinate, *, absolute=False):
    """Closed boundary + original Green quadrature; no fitted coefficients."""
    model = closed_model(physical(np.asarray(liquidity)))
    b = np.log(model[0]/B0)
    x = np.asarray(coordinate)-b if absolute else np.asarray(coordinate)
    if np.any(x.real < P["margin_bounds"][0]) or np.any(x.real > P["margin_bounds"][1]):
        raise ValueError("reference research margin profile")
    positive = np.where(x.real > 0, x, 0)
    call, positive_risk = quadrature_channels(model, positive)
    risk = np.where(x.real > 0, positive_risk, 1-model[2]/model[3]*np.exp(x))
    return np.stack(np.broadcast_arrays(b, call, risk), -1)


def jacobian(fn, ell, x):
    return np.stack((fn(ell+1j*CS, x).imag/CS, fn(ell, x+1j*CS).imag/CS), -1)


def scaled(left, right):
    return float(np.max(abs(left-right)/(1+abs(right))))


def boundary_reference(ell):
    return np.log(closed_model(physical(ell))[0]/B0)


def field(state, theta, evaluator):
    a, h, z = state[0::3], state[1::3], state[2::3]
    ell = .035+theta[2]*np.tanh(z)
    value = evaluator(ell, a, absolute=True)
    b, call, risk = value[:, 0], value[:, 1], value[:, 2]
    x = a-b
    u = np.array([0.0, theta[0]*b[0]/.001])
    return np.stack((-(1+.25*call/(1+call))*(x-.05)-1.62*risk+h+u,
        .03*(1.62*risk-h), theta[1]*(2*x-z)), -1).reshape(6)


def initial(theta, policy, boundary_function):
    p = P["short_dynamics"]
    state = np.array(p["relative_initial"], dtype=np.result_type(theta, float))
    origin = np.array(p["theta"]) if policy == "fixed_a" else theta
    ell = .035+origin[2]*np.tanh(state[2::3])
    # Fixed-a starts use common reference values; fixed-x differentiates b.
    b = boundary_reference(ell) if policy == "fixed_a" else boundary_function(ell)
    state[0::3] += b
    return state


def integrate(theta, policy, profile, rhs, boundary_function):
    state = initial(theta, policy, boundary_function)
    trace = [state.copy()]
    dt = profile["duration"]/profile["steps"]
    for _ in range(profile["steps"]):
        k1 = rhs(state, theta)
        k2 = rhs(state+dt*k1/2, theta)
        k3 = rhs(state+dt*k2/2, theta)
        k4 = rhs(state+dt*k3, theta)
        state = state+dt*(k1+2*k2+2*k3+k4)/6
        trace.append(state.copy())
    return np.asarray(trace)


def terminal_loss(state):
    p = P["short_dynamics"]
    error = state-np.asarray(p["terminal_target"])
    return .5*np.sum(np.asarray(p["terminal_weights"])*error*error)


def check(static):
    q, budget = P["qualification"], P["budgets"]
    ell_grid = np.linspace(*P["liquidity_bounds"], q["liquidity_grid_count"])
    xs = np.asarray(q["margins"])
    grid = np.column_stack((np.repeat(ell_grid, len(xs)), np.tile(xs, len(ell_grid))))
    rng = np.random.default_rng(q["seed"])
    random = rng.uniform([P["liquidity_bounds"][0], P["margin_bounds"][0]],
        [P["liquidity_bounds"][1], P["margin_bounds"][1]], size=(q["random_points"], 2))
    coordinates = np.concatenate((grid, random))
    ell, x = coordinates.T
    candidate = lambda ell, x, **kw: evaluate_numpy(static, ell, x, **kw)
    actual, expected = candidate(ell, x), reference(ell, x)
    aj, rj = jacobian(candidate, ell, x), jacobian(reference, ell, x)
    ve = np.max(abs(actual-expected)/(1+abs(expected)), axis=0)
    je = np.max(abs(aj-rj)/(1+abs(rj)), axis=0)
    near = (x > 0) & (x <= 1e-6)
    near_error = float(np.max(abs(actual[near, 1]/expected[near, 1]-1)))
    zero = np.zeros_like(ell_grid)
    v0, j0 = candidate(ell_grid, zero), jacobian(candidate, ell_grid, zero)
    eps = q["c1_epsilon"]
    cv = max(scaled(candidate(ell_grid, zero+sign*eps), v0) for sign in (-1, 1))
    cj = max(scaled(jacobian(candidate, ell_grid, zero+sign*eps), j0) for sign in (-1, 1))
    cond = condition_numpy(static, ell_grid)
    zero_error = max(float(np.max(abs(v0[:, 2]-(1-cond["rho"])))),
                     float(np.max(abs(j0[:, 2, 1]+cond["rho"]))))
    he, hx = q["finite_difference_liquidity_step"], q["finite_difference_margin_step"]
    ef = np.linspace(P["liquidity_bounds"][0]+2*he, P["liquidity_bounds"][1]-2*he,
        q["finite_difference_liquidity_count"])
    ef = np.repeat(ef, len(q["finite_difference_margins"]))
    xf = np.tile(q["finite_difference_margins"], q["finite_difference_liquidity_count"])
    fd = np.stack(((candidate(ef+he, xf)-candidate(ef-he, xf))/(2*he),
                   (candidate(ef, xf+hx)-candidate(ef, xf-hx))/(2*hx)), -1)
    fd_error = scaled(fd, jacobian(candidate, ef, xf))
    checks = {
        "values_and_jacobians_finite": bool(all(np.all(np.isfinite(v)) for v in (actual, expected, aj, rj))),
        "node_fit": static["document"]["node_fit_max_scaled_error"] < budget["node_fit_scaled"],
        "independent_values": bool(np.max(ve) < budget["value_scaled"]),
        "independent_liquidity_derivatives": bool(np.max(je[:, 0]) < budget["liquidity_jacobian_scaled"]),
        "independent_margin_derivatives": bool(np.max(je[:, 1]) < budget["margin_jacobian_scaled"]),
        "near_contact_call_relative": near_error < budget["near_call_relative"],
        "C1_common_contact": bool(zero_error < 32*np.finfo(float).eps and np.all(v0[:, 1] == 0) and np.all(j0[:, 1] == 0)),
        "C1_near_values": cv < budget["c1_near_value_scaled"],
        "C1_near_jacobians": cj < budget["c1_near_jacobian_scaled"],
        "candidate_finite_difference": fd_error < budget["finite_difference_scaled"]}
    guards = []
    cases = [("ell_low", .0345-1e-8, .01, False), ("ell_high", .0355+1e-8, .01, False),
        ("x_low", .035, -1.-1e-8, False), ("x_high", .035, .3+1e-8, False),
        ("nonfinite", .035, np.nan, False), ("ell_float32", np.float32(.035), .01, False),
        ("x_float32", .035, np.float32(.01), False),
        ("absolute_float32", np.array([.035,.035]), np.array([.01,.02], dtype=np.float32), True)]
    for name, e, xx, absolute in cases:
        try:
            candidate(e, xx, absolute=absolute)
            guards.append({"name": name, "rejected": False})
        except ValueError:
            guards.append({"name": name, "rejected": True})
    checks["profile_and_dtype_guards"] = all(v["rejected"] for v in guards)
    dynamics = []
    theta = np.asarray(P["short_dynamics"]["theta"])
    cb = lambda ell: condition_numpy(static, ell)["b"]
    cf = lambda s, t: field(s, t, candidate)
    rf = lambda s, t: field(s, t, reference)
    for profile in P["short_dynamics"]["profiles"]:
        for policy in P["short_dynamics"]["initial_policies"]:
            ct = integrate(theta, policy, profile, cf, cb)
            rt = integrate(theta, policy, profile, rf, boundary_reference)
            old = integrate(theta, policy, profile, old_short.field, boundary_reference)
            cg, rg = [], []
            for k in range(3):
                probe = theta.astype(complex)+1j*CS*np.eye(3)[k]
                cg.append(float(terminal_loss(integrate(probe, policy, profile, cf, cb)[-1]).imag/CS))
                rg.append(float(terminal_loss(integrate(probe, policy, profile, rf, boundary_reference)[-1]).imag/CS))
            state_error = float(np.max(abs(ct-rt)))
            gradient_error = scaled(np.asarray(cg), np.asarray(rg))
            old_error = float(np.max(abs(rt-old)))
            et = .035+theta[2]*np.tanh(ct[:, 2::3])
            bt = cb(et)
            margins = ct[:, 0::3]-bt
            dynamics.append({"profile": profile, "initial_policy": policy,
                "candidate_initial": ct[0].tolist(), "reference_initial": rt[0].tolist(),
                "candidate_final": ct[-1].tolist(), "reference_final": rt[-1].tolist(),
                "candidate_loss": float(terminal_loss(ct[-1])), "reference_loss": float(terminal_loss(rt[-1])),
                "candidate_theta_gradient": cg, "reference_theta_gradient": rg,
                "trajectory_state_max_error": state_error, "theta_gradient_max_scaled_error": gradient_error,
                "quad_vs_original_short_state_max_error": old_error,
                "sampled_margin_bounds": [float(margins.min()), float(margins.max())],
                "sampled_liquidity_bounds": [float(et.min()), float(et.max())],
                "boundary_range_per_cell": np.ptp(bt, axis=0).tolist()})
            key = profile["name"]+"_"+policy
            checks[key+"_state"] = state_error < budget["short_trajectory_state_atol"]
            checks[key+"_theta_gradient"] = gradient_error < budget["short_parameter_gradient_scaled"]
            checks[key+"_old_short_identity"] = old_error < budget["old_short_reference_atol"]
    worst = []
    for channel in range(3):
        at = int(np.argmax(abs(actual[:, channel]-expected[:, channel])/(1+abs(expected[:, channel]))))
        worst.append({"output": P["output_order"][channel], "index": at,
            "liquidity": float(ell[at]), "margin": float(x[at]),
            "candidate": float(actual[at, channel]), "reference": float(expected[at, channel])})
    return {"checks": checks, "points": len(coordinates), "jacobian_entries": aj.size,
        "coordinates_little_endian_float64_sha256": hashlib.sha256(coordinates.astype("<f8").tobytes()).hexdigest(),
        "max_scaled_value_errors_b_A_R": ve.tolist(),
        "max_scaled_jacobian_errors_rows_b_A_R_columns_ell_x": je.tolist(),
        "near_call_relative_error": near_error, "near_call_points": int(near.sum()),
        "C1_zero_formula_error": zero_error, "C1_near_value_error": cv,
        "C1_near_jacobian_error": cj, "candidate_fd_max_scaled_error": fd_error,
        "guards": guards, "worst_value_cases": worst, "short_dynamics": dynamics}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    started = time.perf_counter()
    static = prepare_numpy(args.table)
    for name, digest in static["document"]["sources"].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != digest:
            raise ValueError("frozen table source changed: "+name)
    paths = [Path(__file__), PROTOCOL, HERE/"liquidity_field.py",
        HERE/"liquidity_field_strict.py", HERE/"liquidity_field_build.py",
        HERE/"numpy_contact_reference.py", HERE/"adaptive_cycle_reference.py",
        HERE/"adaptive_cycle_protocol_v1.json", HERE/"adaptive_boundary_reference.py",
        HERE/"adaptive_boundary_protocol_v1.json", args.table,
        HERE.parents[1]/"tools/hcsn/native_contact_20261213/tensor_kernel.py"]
    sources = {str(v.resolve().relative_to(HERE.parents[1])): hashlib.sha256(v.read_bytes()).hexdigest() for v in paths}
    try:
        result = check(static)
        status = "pass" if all(result["checks"].values()) else "fail"
    except Exception as error:
        result = {"checks": {"qualification_completed": False},
                  "error": {"type": type(error).__name__, "message": str(error)}}
        status = "fail"
    result.update(schema="hcsn-liquidity-field-finite-cpu-qualification-v1", status=status,
        protocol=P, sources=sources, table_sha256=static["sha256"],
        runtime={"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        elapsed_seconds=time.perf_counter()-started, torch_runtime_executed=False,
        optimizer_steps=0, uniform_error_proved=False, full_eight_parameter_gradient_api=False)
    with args.output.open("x") as handle:
        handle.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": status, "checks": result["checks"], "error": result.get("error"),
        "elapsed_seconds": result["elapsed_seconds"]}))
    if status != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
