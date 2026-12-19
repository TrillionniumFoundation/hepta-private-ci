"""Frozen finite diagnostics for original and guarded two-cell clock fields."""

import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from guarded_clock import BoundedClock, GuardedClock
from proof import derive

HERE = Path(__file__).resolve().parent


def diagnostics(model, state, theta):
    _, x, _, _, bz, _, _ = model.components(state, theta, True)
    derivative = model.rhs(state, theta)
    q = (x - model.low) * (model.high - x) / (-model.low * model.high)
    velocity = derivative.copy()
    relative = q * derivative[..., 0::3] / model.coordinate_rate
    velocity[..., 0::3] = relative + bz * derivative[..., 2::3]
    guard = model.guard(x) if isinstance(model, GuardedClock) else np.zeros_like(x)
    return x, q, guard, relative, velocity


def integrate(model, theta, duration, protocol, events=True, sampled=True):
    calls = 0
    def rhs(t, state):
        nonlocal calls
        calls += 1
        if calls > protocol["solver"]["max_rhs_calls"]:
            raise RuntimeError("frozen RHS evaluation budget exceeded")
        return model.rhs(state, theta)
    event_functions = []
    if events:
        for cell in range(2):
            for section in protocol["crossing_sections"]:
                def crossing(t, state, cell=cell, section=section):
                    return float(model.margin(state[3 * cell]) - section)
                crossing.direction = 0
                crossing.terminal = False
                event_functions.append(crossing)
    solver = protocol["solver"]
    grid = np.linspace(0, duration, int(round(duration / protocol["output_step"])) + 1) if sampled else None
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    result = solve_ivp(rhs, (0, duration), model.initial(theta), method=solver["method"],
                       rtol=solver["rtol"], atol=solver["atol"], max_step=solver["max_step"],
                       t_eval=grid, events=event_functions or None)
    timing = {"wall_seconds": time.perf_counter() - start_wall,
              "process_seconds": time.process_time() - start_cpu, "rhs_calls": calls}
    return result, timing


def trajectory_record(name, model, theta, duration, protocol, proof):
    solution, timing = integrate(model, theta, duration, protocol)
    states = solution.y.T
    x, q, guard, relative, velocity = diagnostics(model, states, theta)
    crossings = []
    for index, times in enumerate(solution.t_events):
        cell, section_index = divmod(index, len(protocol["crossing_sections"]))
        directions = []
        for state in solution.y_events[index]:
            directions.append(int(np.sign(diagnostics(model, state, theta)[3][cell])))
        crossings.append({"cell": cell, "section": protocol["crossing_sections"][section_index],
                          "times": times.tolist(), "directions": directions,
                          "upward": directions.count(1), "downward": directions.count(-1),
                          "zero_velocity": directions.count(0)})
    low = proof["exact_values"]["inner_low"]["approximate_display_only"]
    high = proof["exact_values"]["inner_high"]["approximate_display_only"]
    floor = proof["exact_values"]["q_uniform_lower_bound"]["approximate_display_only"]
    summary = {"model": name, "duration": duration, "solver_success": bool(solution.success),
               "solver_message": solution.message, "timing": timing,
               "sample_count": len(solution.t), "clock_min_per_cell": q.min(axis=0).tolist(),
               "clock_max_per_cell": q.max(axis=0).tolist(), "margin_min_per_cell": x.min(axis=0).tolist(),
               "margin_max_per_cell": x.max(axis=0).tolist(),
               "guard_active_sample_fraction": np.mean(guard != 0, axis=0).tolist(),
               "guard_max_absolute": np.max(abs(guard), axis=0).tolist(),
               "sampled_intrinsic_time_trapezoid": np.trapezoid(q, solution.t, axis=0).tolist(),
               "final_relative_velocity": relative[-1].tolist(),
               "final_absolute_velocity": velocity[-1].tolist(),
               "final_absolute_velocity_max_norm": float(np.max(abs(velocity[-1]))),
               "final_state": states[-1].tolist(), "final_margin": x[-1].tolist(),
               "crossings": crossings,
               "sampled_inner_interval_and_clock_floor": bool(np.all(x >= low) and np.all(x <= high)
                   and np.all(q >= floor)) if name == "guarded" else None,
               "extrema_scope": "Fixed output-grid samples; event roots come from DOP853 root detection. Neither is a rigorous numerical trajectory enclosure."}
    raw = {"model": name, "duration": duration, "time": solution.t.tolist(),
           "state": states.tolist(), "margin": x.tolist(), "clock": q.tolist(), "guard": guard.tolist()}
    return summary, raw


def rk4(model, theta, duration, steps, sensitivity=False):
    state = model.initial(theta)
    tangent = np.zeros((state.size, theta.size))
    for _ in range(steps):
        state, jy, jt, _ = model.step(state, theta, duration / steps, derivatives=sensitivity)
        if sensitivity:
            tangent = jy @ tangent + jt
    if not sensitivity:
        return state, model.loss(state, theta)
    gy, gt = model.terminal_derivatives(state, theta)
    return state, gy @ tangent + gt


def short_checks(name, model, theta, protocol):
    short = protocol["short_rk4"]
    duration, steps = short["duration"], short["steps"]
    start = time.perf_counter()
    state, tangent_gradient = rk4(model, theta, duration, steps, True)
    complex_gradient, finite_gradient = [], []
    for j, step in enumerate(protocol["gradient_fd_steps"]):
        perturbed = theta.astype(complex)
        perturbed[j] += 1j * protocol["complex_step"]
        complex_gradient.append(float(rk4(model, perturbed, duration, steps)[1].imag / protocol["complex_step"]))
        plus, minus = theta.copy(), theta.copy()
        plus[j] += step
        minus[j] -= step
        finite_gradient.append(float((rk4(model, plus, duration, steps)[1]
                                      - rk4(model, minus, duration, steps)[1]) / (2 * step)))
    reference, timing = integrate(model, theta, duration, protocol, events=False, sampled=False)
    state_error = np.max(abs(model.absolute(state, theta) - model.absolute(reference.y[:, -1], theta)))
    finite_error = abs(tangent_gradient - finite_gradient)
    complex_error = abs(tangent_gradient - complex_gradient)
    budget = protocol["gradient_budget"]
    allowed = budget["absolute"] + budget["relative"] * abs(tangent_gradient)
    return {"model": name, "duration": duration, "steps": steps,
            "absolute_state_error_vs_DOP853": float(state_error),
            "tangent_gradient": tangent_gradient.tolist(), "whole_trajectory_complex_gradient": complex_gradient,
            "central_difference_gradient": finite_gradient, "finite_error": finite_error.tolist(),
            "complex_error": complex_error.tolist(), "wall_seconds_including_reference": time.perf_counter() - start,
            "reference_timing": timing,
            "passed": bool(reference.success and state_error <= short["state_absolute_budget"]
                and np.all(finite_error <= allowed) and np.all(complex_error <= allowed)),
            "scope": "Short discrete-RK4 terminal-loss gradient only; no trained task or long-horizon gradient guarantee."}


def active_guard_derivative(model, theta, protocol):
    state = model.initial(theta, relative=protocol["active_guard_relative_probe"])
    _, jy, jt = model.local_derivatives(state, theta)
    analytic = np.concatenate((jy, jt), axis=1)
    numerical = np.empty_like(analytic)
    steps = [protocol["state_fd_step"]] * 6 + protocol["gradient_fd_steps"]
    for j, step in enumerate(steps):
        ys = [state.copy(), state.copy()]
        ts = [theta.copy(), theta.copy()]
        for sign, index in ((1, 0), (-1, 1)):
            if j < 6:
                ys[index][j] += sign * step
            else:
                ts[index][j - 6] += sign * step
        numerical[:, j] = (model.rhs(ys[0], ts[0]) - model.rhs(ys[1], ts[1])) / (2 * step)
    error = abs(analytic - numerical)
    budget = protocol["gradient_budget"]
    allowed = budget["absolute"] + budget["relative"] * abs(analytic)
    return {"state": state.tolist(), "guard": model.guard(model.margin(state[0::3])).tolist(),
            "complex_step_jacobian": analytic.tolist(), "central_difference_jacobian": numerical.tolist(),
            "absolute_errors": error.tolist(), "maximum_absolute_error": float(error.max()),
            "passed": bool(np.all(error <= allowed)),
            "scope": "Both smooth guard collars active; real-branch complex-step derivative versus real finite differences."}


def main():
    protocol_path = HERE / "protocol.json"
    protocol_bytes = protocol_path.read_bytes()
    protocol = json.loads(protocol_bytes)
    for name in ("RESULTS.json", "raw_trajectories.json"):
        if (HERE / name).exists():
            raise FileExistsError("retain frozen observations; output already exists: " + name)
    theorem = derive()
    if theorem["status"] != "pass":
        raise ValueError("conditional exact inequalities did not pass")
    theta = np.array(protocol["theta"], dtype=np.float64)
    models = {"original": BoundedClock(), "guarded": GuardedClock()}
    summaries, raw, failures = [], [], []
    total_start = time.perf_counter()
    for profile in protocol["runs"]:
        name, duration = profile["model"], profile["duration"]
        try:
            summary, trajectory = trajectory_record(name, models[name], theta, duration, protocol, theorem)
            summaries.append(summary)
            raw.append(trajectory)
            print(json.dumps({"model": name, "duration": duration, "qmin": summary["clock_min_per_cell"],
                              "guard_fraction": summary["guard_active_sample_fraction"],
                              "wall_seconds": summary["timing"]["wall_seconds"]}), flush=True)
        except (ValueError, RuntimeError, FloatingPointError) as exc:
            failures.append({"model": name, "duration": duration, "error": type(exc).__name__ + ": " + str(exc)})
    short = [short_checks(name, model, theta, protocol) for name, model in models.items()]
    local = active_guard_derivative(models["guarded"], theta, protocol)
    unchanged = protocol_path.read_bytes() == protocol_bytes and derive()["status"] == "pass"
    passed = (not failures and unchanged and all(s["solver_success"] for s in summaries)
              and all(s["sampled_inner_interval_and_clock_floor"] for s in summaries if s["model"] == "guarded")
              and all(s["passed"] for s in short) and local["passed"])
    result = {"schema": "hcsn-guarded-clock-finite-diagnostics-v1", "passed": bool(passed),
              "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
              "source_unchanged": unchanged, "source_sha256": protocol["source_sha256"],
              "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                          "platform": platform.platform(), "device": "local CPU, no GPU or energy measurement",
                          "total_wall_seconds": time.perf_counter() - total_start},
              "theorem_status": theorem["status"], "runs": summaries, "failures": failures,
              "short_rk4_checks": short, "active_guard_derivative": local,
              "claims": {"conditional_real_arithmetic_clock_floor": True,
                         "finite_sample_floor_observed": bool(passed), "universal_spiking": False,
                         "nonvanishing_long_horizon_gradients": False, "trained_task_advantage": False,
                         "hardware_speed_advantage": False, "energy_advantage": False},
              "limits": protocol["limits"]}
    for name, content in (("raw_trajectories.json", raw), ("RESULTS.json", result)):
        with (HERE / name).open("x") as stream:
            json.dump(content, stream, indent=2, allow_nan=False)
            stream.write("\n")
    print(json.dumps({"passed": bool(passed), "failures": failures,
                      "total_wall_seconds": result["runtime"]["total_wall_seconds"]}, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
