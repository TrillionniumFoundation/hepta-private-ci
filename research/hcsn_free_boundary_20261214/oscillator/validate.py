"""Fixed-horizon oscillator observations and finite discrete-BP checks."""

import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from model import AutonomousOscillator
from proof import derive

HERE = Path(__file__).resolve().parent


def solve(model, gain, protocol):
    calls = 0
    def rhs(t, state):
        nonlocal calls
        calls += 1
        if calls > protocol["solver"]["max_rhs_calls"]:
            raise RuntimeError("frozen RHS budget exceeded")
        return model.rhs(state, gain)
    def section(t, state):
        return state[0] - model.section
    section.direction, section.terminal = 0, False
    duration = protocol["duration"]
    grid = np.linspace(0, duration, int(round(duration / protocol["output_step"])) + 1)
    settings = protocol["solver"]
    start, cpu = time.perf_counter(), time.process_time()
    solution = solve_ivp(rhs, (0, duration), model.initial(), method=settings["method"],
                         rtol=settings["rtol"], atol=settings["atol"], max_step=settings["max_step"],
                         t_eval=grid, events=section)
    timing = {"wall_seconds": time.perf_counter() - start, "process_seconds": time.process_time() - cpu,
              "rhs_calls": calls, "solver_nfev": solution.nfev}
    states = solution.y.T
    x = states[:, 0]
    q = (x - model.low) * (model.high - x) / (-model.low * model.high)
    guards = np.array([model.guard(v)[0] for v in x])
    channels = np.array([model.channels(v) for v in x])
    events = []
    for t, state in zip(solution.t_events[0], solution.y_events[0]):
        velocity = model.rhs(state, gain)[0]
        events.append({"time": float(t), "state": state.tolist(), "x_velocity": float(velocity),
                       "direction": int(np.sign(velocity))})
    upward = [e for e in events if e["direction"] == 1]
    up_times = np.array([e["time"] for e in upward])
    return_h = np.array([e["state"][1] for e in upward])
    periods = np.diff(up_times)
    cycles = []
    for left, right in zip(up_times[:-1], up_times[1:]):
        samples = x[(solution.t >= left) & (solution.t <= right)]
        cycles.append({"start": float(left), "end": float(right),
                       "sampled_x_min": float(samples.min()), "sampled_x_max": float(samples.max()),
                       "sampled_x_amplitude": float(np.ptp(samples))})
    tail = solution.t >= protocol["tail_window_start"]
    low, high = model.low + model.margin, model.high - model.margin
    floor = model.margin * (model.high - model.low - model.margin) / (-model.low * model.high)
    summary = {"gain": gain, "solver_success": bool(solution.success), "message": solution.message,
               "timing": timing, "sample_count": len(x), "x_min": float(x.min()), "x_max": float(x.max()),
               "h_min": float(states[:, 1].min()), "h_max": float(states[:, 1].max()),
               "q_min": float(q.min()), "q_max": float(q.max()),
               "guard_active_fraction": float(np.mean(guards != 0)), "guard_abs_max": float(abs(guards).max()),
               "sampled_inner_rectangle_and_q_floor": bool(np.all(x >= low) and np.all(x <= high)
                   and np.all(states[:, 1] >= 0) and np.all(states[:, 1] <= gain) and np.all(q >= floor)),
               "equilibrium": model.equilibrium(gain).tolist(), "final_state": states[-1].tolist(),
               "final_velocity": model.rhs(states[-1], gain).tolist(),
               "tail_x_min": float(x[tail].min()), "tail_x_max": float(x[tail].max()),
               "tail_x_amplitude": float(np.ptp(x[tail])), "events": events,
               "upward_crossing_count": len(upward), "upward_times": up_times.tolist(),
               "upward_return_h": return_h.tolist(), "successive_return_h_differences": np.diff(return_h).tolist(),
               "upward_return_periods": periods.tolist(), "sampled_cycles": cycles,
               "last_three_period_relative_spread": float(np.ptp(periods[-3:]) / np.mean(periods[-3:])) if len(periods) >= 3 else None,
               "at_least_five_upward_crossings_observed": len(upward) >= 5,
               "scope": "Finite event roots and sampled extrema, not a validated orbit enclosure or proof of uniqueness/stability rate."}
    raw = {"gain": gain, "time": solution.t.tolist(), "state": states.tolist(),
           "call": channels[:, 0].tolist(), "risk": channels[:, 1].tolist(), "clock": q.tolist(), "guard": guards.tolist()}
    return summary, raw


def rk4_step(model, state, parameters, dt, derivatives=False):
    if not derivatives:
        f = lambda y: model.rhs(y, *parameters)
        k1 = f(state)
        k2 = f(state + dt * k1 / 2)
        k3 = f(state + dt * k2 / 2)
        k4 = f(state + dt * k3)
        return state + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6, None, None
    eye = np.eye(2)
    k1, j1, p1 = model.derivatives(state, *parameters)
    k2, a2, b2 = model.derivatives(state + dt * k1 / 2, *parameters)
    j2, p2 = a2 @ (eye + dt * j1 / 2), b2 + a2 @ (dt * p1 / 2)
    k3, a3, b3 = model.derivatives(state + dt * k2 / 2, *parameters)
    j3, p3 = a3 @ (eye + dt * j2 / 2), b3 + a3 @ (dt * p2 / 2)
    k4, a4, b4 = model.derivatives(state + dt * k3, *parameters)
    j4, p4 = a4 @ (eye + dt * j3), b4 + a4 @ (dt * p3)
    return (state + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6,
            eye + dt * (j1 + 2 * j2 + 2 * j3 + j4) / 6,
            dt * (p1 + 2 * p2 + 2 * p3 + p4) / 6)


def discrete_loss(model, values, protocol, backward=False):
    state, parameters = values[:2].copy(), values[2:]
    short = protocol["finite_bp"]
    stages = []
    for _ in range(short["steps"]):
        state, jac, parameter_jac = rk4_step(model, state, parameters, short["duration"] / short["steps"], backward)
        if backward:
            stages.append((jac, parameter_jac))
    residual = state - np.array(short["target"])
    loss = .5 * np.sum(residual * residual)
    if not backward:
        return state, loss
    adjoint, gradient = residual.copy(), np.zeros(2)
    for jac, parameter_jac in reversed(stages):
        gradient += adjoint @ parameter_jac
        adjoint = adjoint @ jac
    return state, np.concatenate((adjoint, gradient))


def finite_bp(model, gain, protocol):
    short = protocol["finite_bp"]
    values = np.array([*protocol["initial"], gain, protocol["epsilon"]])
    start = time.perf_counter()
    state, backward = discrete_loss(model, values, protocol, True)
    complex_gradient, finite_gradient = [], []
    for j, step in enumerate(short["fd_steps"]):
        complex_values = values.astype(complex)
        complex_values[j] += 1j * short["complex_step"]
        complex_gradient.append(float(discrete_loss(model, complex_values, protocol)[1].imag / short["complex_step"]))
        plus, minus = values.copy(), values.copy()
        plus[j] += step
        minus[j] -= step
        finite_gradient.append(float((discrete_loss(model, plus, protocol)[1] - discrete_loss(model, minus, protocol)[1]) / (2 * step)))
    reference = solve_ivp(lambda t, y: model.rhs(y, gain), (0, short["duration"]), model.initial(),
                          method="DOP853", rtol=1e-10, atol=1e-12, max_step=.05)
    state_error = float(np.max(abs(state - reference.y[:, -1])))
    allowed = short["gradient_absolute_budget"] + short["gradient_relative_budget"] * abs(backward)
    ce, fe = abs(backward - complex_gradient), abs(backward - finite_gradient)
    return {"gain": gain, "variables": ["initial_x", "initial_h", "gain", "epsilon"],
            "backpropagation_gradient": backward.tolist(), "whole_trajectory_complex_gradient": complex_gradient,
            "central_difference_gradient": finite_gradient, "complex_absolute_error": ce.tolist(),
            "finite_absolute_error": fe.tolist(), "absolute_state_error_vs_DOP853": state_error,
            "wall_seconds": time.perf_counter() - start,
            "passed": bool(reference.success and state_error <= short["state_absolute_budget"]
                and np.all(ce <= allowed) and np.all(fe <= allowed)),
            "scope": "Reverse-mode differentiation of a finite discrete RK4 trajectory and a fixed scalar readout loss. No task training, event-time gradient, or long-horizon conditioning claim."}


def main():
    protocol_bytes = (HERE / "protocol.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    for name in ("RESULTS.json", "raw_trajectories.json"):
        if (HERE / name).exists():
            raise FileExistsError("preserve observations; choose a fresh copied run directory")
    theorem = derive()
    if theorem["status"] != "pass":
        raise ValueError("exact inequalities did not pass")
    model = AutonomousOscillator()
    summaries, raw, failures = [], [], []
    start = time.perf_counter()
    for gain in protocol["gains"]:
        try:
            summary, samples = solve(model, gain, protocol)
            summaries.append(summary)
            raw.append(samples)
            print(json.dumps({"gain": gain, "upward_crossings": summary["upward_crossing_count"],
                              "periods": summary["upward_return_periods"], "qmin": summary["q_min"],
                              "tail_amplitude": summary["tail_x_amplitude"], "timing": summary["timing"]}), flush=True)
        except (ValueError, RuntimeError, FloatingPointError) as exc:
            failures.append({"gain": gain, "error": type(exc).__name__ + ": " + str(exc)})
    bp = [finite_bp(model, gain, protocol) for gain in protocol["gains"]]
    unchanged = (HERE / "protocol.json").read_bytes() == protocol_bytes and derive()["status"] == "pass"
    passed = not failures and unchanged and all(s["solver_success"] and s["sampled_inner_rectangle_and_q_floor"] for s in summaries) and all(b["passed"] for b in bp)
    result = {"schema": "hcsn-autonomous-oscillator-finite-diagnostics-v1", "passed": bool(passed),
              "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(), "source_unchanged": unchanged,
              "source_sha256": protocol["source_sha256"], "theorem_status": theorem["status"],
              "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                          "platform": platform.platform(), "device": "local CPU", "total_wall_seconds": time.perf_counter() - start},
              "runs": summaries, "failures": failures, "finite_bp": bp,
              "claims": {"selected_approximate_field_periodic_orbit_existence": True,
                         "unique_cycle": False, "global_unique_attractor": False, "stability_rate": False,
                         "nondegenerate_Hopf": False, "coupled_network_periodicity": False,
                         "boundary_only_variable_message_at_zero_amplitude": False,
                         "task_training_advantage": False, "hardware_advantage": False},
              "limits": protocol["limits"]}
    for name, content in (("raw_trajectories.json", raw), ("RESULTS.json", result)):
        with (HERE / name).open("x") as stream:
            json.dump(content, stream, indent=2, allow_nan=False)
            stream.write("\n")
    print(json.dumps({"passed": bool(passed), "failures": failures, "total_wall_seconds": result["runtime"]["total_wall_seconds"]}, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
