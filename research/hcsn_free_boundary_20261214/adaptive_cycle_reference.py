"""Numerical periodic orbit and event-Jacobian diagnostics, without Torch."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from numpy_contact_reference import CENTER, cdf, closed_model, physical


HERE = Path(__file__).resolve().parent
P_PATH = HERE / "adaptive_cycle_protocol_v1.json"
P = json.loads(P_PATH.read_text())
KERNEL = HERE.parents[1] / "tools/hcsn/native_contact_20261213/tensor_kernel.py"
constants = {}
for node in ast.parse(KERNEL.read_text()).body:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in ("_NODES", "_WEIGHTS"):
                constants[target.id] = np.array(ast.literal_eval(node.value))
NODES = np.concatenate(((1-constants["_NODES"])/2, (1+constants["_NODES"])/2))
WEIGHTS = np.tile(constants["_WEIGHTS"]/2, 2)
BASE_BOUNDARY = closed_model(CENTER)[0]
CS = 1e-28


def quadrature_channels(model, x):
    x = np.asarray(x)
    if np.any(x.real < P["margin_guard"][0]) or np.any(x.real > P["margin_guard"][1]):
        raise ValueError("quadrature margin profile")
    boundary, _, recovery, infinity, a, z, h, s2, scale, p, w, d, delta, tax, coupon, maturity = model
    positive = np.where(x.real > 0, x, 0)
    at, gap = positive[..., None]*NODES, positive[..., None]*(1-NODES)
    aq, hq, sq = a[..., None], h[..., None], scale[..., None]
    f = cdf(-at/sq-aq*sq)+np.exp(-2*aq*at)*cdf(-at/sq+aq*sq)
    g = np.exp((-aq+hq)*at)*cdf(-at/sq-hq*sq)+np.exp((-aq-hq)*at)*cdf(-at/sq+hq*sq)
    bond = w[..., None]+d[..., None]*(1-f)+(recovery/maturity-w)[..., None]*g
    flow = (delta*boundary)[..., None]*np.exp(at)-((1-tax)*coupon+p)[..., None]+bond
    e_kernel = np.exp(-(z+a)[..., None]*gap)*np.expm1(2*z[..., None]*gap)
    equity = -positive/(z*s2)*(e_kernel*flow*WEIGHTS).sum(-1)
    decay = np.exp(-(h+a)*positive)
    m_kernel = np.exp(-(h+a)[..., None]*gap)*np.expm1(2*h[..., None]*gap)
    debt = recovery*decay+recovery*(1+h+a)/(2*h)*decay*np.expm1(2*h*positive)
    debt -= positive/(h*s2)*(m_kernel*((coupon+p)[..., None]-bond)*WEIGHTS).sum(-1)
    equity = np.where(x.real <= 0, 0, equity)
    debt = np.where(x.real <= 0, recovery*np.exp(x), debt)
    return equity/boundary, 1-debt/infinity


def boundary(z, amplitude):
    return np.log(closed_model(physical(.035+amplitude*np.tanh(z)))[0]/BASE_BOUNDARY)


def observations(state, amplitude):
    a, _, z = np.moveaxis(np.asarray(state), -1, 0)
    liquidity = .035+amplitude*np.tanh(z)
    model = closed_model(physical(liquidity))
    b = np.log(model[0]/BASE_BOUNDARY)
    x = a-b
    return x, b, liquidity, quadrature_channels(model, x)


def field(_, state, amplitude):
    x, _, _, (call, risk) = observations(state, amplitude)
    _, recovery, z = state
    return np.array([-(1+.25*call/(1+call))*(x-.05)-1.62*risk+recovery,
        .03*(1.62*risk-recovery), P["adaptation_rate"]*(P["adaptation_gain"]*x-z)])


def state_jacobian(state, amplitude):
    return np.column_stack([field(0, state+1j*CS*np.eye(3)[i], amplitude).imag/CS for i in range(3)])


def section_event(amplitude):
    def event(_, state):
        return state[0]-boundary(state[2], amplitude)-.05
    event.direction = 1
    return event


def solve(state, amplitude, duration, augmented=False):
    event = section_event(amplitude)
    if augmented:
        def rhs(t, full):
            local = field(t, full[:3], amplitude)
            tangent = state_jacobian(full[:3], amplitude)@full[3:].reshape(3, 3)
            return np.concatenate((local, tangent.ravel()))
        initial = np.concatenate((state, np.eye(3).ravel()))
        return solve_ivp(rhs, (0, duration), initial, **P["solver"])
    return solve_ivp(lambda t, y: field(t, y, amplitude), (0, duration), state,
                     events=event, dense_output=True, **P["solver"])


def next_return(section, amplitude, period):
    state = np.array([.05+boundary(section[1], amplitude), section[0], section[1]])
    solution = solve(state, amplitude, 1.2*period)
    hits = np.nonzero(solution.t_events[0] > 1e-4)[0]
    if not solution.success or not len(hits):
        raise ValueError("no numerical transverse return")
    index = hits[0]
    return solution.y_events[0][index, 1:], float(solution.t_events[0][index])


def run(amplitude):
    _, risk_at_rest = quadrature_channels(closed_model(CENTER), np.array(.05))
    initial = np.array([P["initial_margin"]+boundary(P["initial_adaptation"], amplitude),
                        1.62*risk_at_rest, P["initial_adaptation"]])
    solution = solve(initial, amplitude, P["duration_model_units"])
    if not solution.success:
        raise ValueError(solution.message)
    times, states = solution.t_events[0], solution.y_events[0]
    keep = times > 1e-4
    times, states = times[keep], states[keep]
    if len(times) < 4:
        raise ValueError("fewer than four numerical returns")
    periods = np.diff(times)[-P["last_period_count"]:]
    period, start = float(periods[-1]), states[-2]
    variational = solve(start, amplitude, period, True)
    if not variational.success:
        raise ValueError(variational.message)
    end = variational.y[:3, -1]
    monodromy = variational.y[3:, -1].reshape(3, 3)
    bz_start = boundary(start[2]+1j*CS, amplitude).imag/CS
    bz_end = boundary(end[2]+1j*CS, amplitude).imag/CS
    normal = np.array([1., 0., -bz_end])
    velocity = field(0, end, amplitude)
    projection = np.eye(3)-np.outer(velocity, normal)/(normal@velocity)
    tangent = np.array([[0., bz_start], [1., 0.], [0., 1.]])
    return_jacobian = (projection@monodromy@tangent)[1:]
    fd_columns, fd_observations = [], []
    step = P["return_map_fd_step"]
    for coordinate in range(2):
        offset = np.eye(2)[coordinate]*step
        plus, plus_time = next_return(start[1:]+offset, amplitude, period)
        minus, minus_time = next_return(start[1:]-offset, amplitude, period)
        fd_columns.append((plus-minus)/(2*step))
        fd_observations.append({"coordinate": coordinate, "step": step, "plus_return": plus.tolist(),
            "minus_return": minus.tolist(), "plus_time": plus_time, "minus_time": minus_time})
    fd = np.column_stack(fd_columns)
    eigenvalues = np.linalg.eigvals(return_jacobian)
    sample_times = np.linspace(times[-2], times[-1], P["phase_samples"])
    trace = solution.sol(sample_times).T
    x, b, liquidity, _ = observations(trace, amplitude)
    section_spread = float(np.max(np.ptp(states[-3:, 1:], axis=0)))
    return {"amplitude": amplitude, "initial_state": initial.tolist(), "returns": len(times),
        "all_return_times": times.tolist(), "all_return_states": states.tolist(),
        "last_periods": periods.tolist(), "last_period_spread": float(np.ptp(periods)),
        "last_section_state_spread": section_spread,
        "variational_endpoint_residual": float(np.max(abs(end-states[-1]))),
        "return_jacobian": return_jacobian.tolist(), "return_jacobian_fd": fd.tolist(),
        "return_jacobian_max_error": float(np.max(abs(return_jacobian-fd))),
        "numerical_return_eigenvalues": [[float(v.real), float(v.imag)] for v in eigenvalues],
        "return_spectral_radius": float(np.max(abs(eigenvalues))),
        "positive_transversality": float(normal@velocity),
        "fd_observations": fd_observations, "phase_times": (sample_times-times[-2]).tolist(),
        "phase_states": trace.tolist(), "phase_margin": x.tolist(), "phase_log_boundary": b.tolist(),
        "sampled_margin_min": float(x.min()), "sampled_margin_max": float(x.max()),
        "sampled_log_boundary_range": float(np.ptp(b)),
        "sampled_liquidity_range": [float(liquidity.min()), float(liquidity.max())],
        "function_evaluations": solution.nfev, "variational_function_evaluations": variational.nfev}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    rows, failures = [], []
    for amplitude in P["amplitudes"]:
        try:
            rows.append(run(amplitude))
        except Exception as error:
            failures.append({"amplitude": amplitude, "error_type": type(error).__name__, "message": str(error)})
    b = P["budgets"]
    checks = {"all_frozen_amplitudes_executed": len(rows) == len(P["amplitudes"]) and not failures}
    for row in rows:
        prefix = "control" if row["amplitude"] == 0 else "adaptive"
        checks.update({prefix+"_enough_returns": row["returns"] >= b["minimum_returns"],
            prefix+"_period_recurrence": row["last_period_spread"] < b["last_period_spread"],
            prefix+"_section_recurrence": row["last_section_state_spread"] < b["last_section_state_spread"],
            prefix+"_variational_endpoint": row["variational_endpoint_residual"] < b["variational_endpoint_residual"],
            prefix+"_event_jacobian": row["return_jacobian_max_error"] < b["return_jacobian_atol"],
            prefix+"_numerical_attraction": row["return_spectral_radius"] < b["return_spectral_radius_max"],
            prefix+"_transverse_section": row["positive_transversality"] > b["positive_transversality_min"],
            prefix+"_cross_zero_cycle": row["sampled_margin_min"] < b["cycle_margin_min_upper"] and row["sampled_margin_max"] > b["cycle_margin_max_lower"],
            prefix+"_boundary_behavior": (row["sampled_log_boundary_range"] < b["control_log_boundary_range_max"] if prefix == "control" else row["sampled_log_boundary_range"] > b["adaptive_log_boundary_range_min"])})
    sources = {str(path.relative_to(HERE.parents[1])): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in [Path(__file__), P_PATH, HERE/"numpy_contact_reference.py", KERNEL]}
    result = {"schema": "hcsn-adaptive-cycle-finite-diagnostic-v1", "status": "pass" if all(checks.values()) else "fail",
        "protocol": P, "sources": sources, "checks": checks, "failures": failures, "rows": rows,
        "runtime": {"numpy": np.__version__, "scipy": scipy.__version__, "torch_used": False},
        "elapsed_seconds": time.perf_counter()-started,
        "interpretation": "Numerical periodicity and return-map derivatives only. An eigenvalue near numerical zero is not a resolved exact multiplier or an interval proof."}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": result["status"], "checks": checks, "failures": failures, "elapsed_seconds": result["elapsed_seconds"]}))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
