"""Frozen bounded-clock protocol, with retained failures and controls."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from bounded_clock import BoundedClock, HERE, PROTOCOL, StageDomainError


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def integrate(model, theta, profile, *, derivatives=False, clock=True):
    state = model.initial(theta, clock)
    states, jacobians = [state.copy()], []
    dt = profile["duration"]/profile["steps"]
    extrema = [np.inf, -np.inf]
    rejected = None
    for index in range(profile["steps"]):
        try:
            state, js, jp, stages = model.step(state, theta, dt, derivatives, clock)
        except StageDomainError as exc:
            b = model.boundary(exc.state[2::3], theta)[0]["b"]
            rejected = {"step": index, "stage": exc.stage, "accepted_time": index*dt,
                        "reason": str(exc), "rejected_state": exc.state.real.tolist(),
                        "rejected_margins": (exc.state[0::3]-b).real.tolist(),
                        "last_accepted_state": states[-1].real.tolist()}
            break
        stage_array = np.asarray(stages)
        _, margins, *_ = model.components(stage_array, theta, clock)
        extrema = [min(extrema[0], float(margins.real.min())),
                   max(extrema[1], float(margins.real.max()))]
        states.append(state.copy())
        if derivatives:
            jacobians.append((js, jp))
    return np.asarray(states), jacobians, extrema, rejected


def gradient_check(model, theta, profile, states, jacobians):
    adjoint, direct = model.terminal_derivatives(states[-1], theta)
    forward = np.zeros((6, 3))
    for js, jp in jacobians:
        forward = js@forward+jp
    forward_gradient = adjoint@forward+direct
    reverse = direct.copy()
    for js, jp in reversed(jacobians):
        reverse += jp.T@adjoint
        adjoint = js.T@adjoint
    fd, perturbations = [], []
    for i, step in enumerate(model.protocol["gradient_fd_steps"]):
        offset = np.eye(3)[i]*step
        plus = integrate(model, theta+offset, profile)[0][-1]
        minus = integrate(model, theta-offset, profile)[0][-1]
        lp, lm = model.loss(plus, theta+offset), model.loss(minus, theta-offset)
        fd.append(float((lp-lm)/(2*step)))
        perturbations.append({"coordinate": i, "step": step,
                              "plus_loss": float(lp), "minus_loss": float(lm)})
    fd = np.asarray(fd)
    budgets = model.protocol["gradient_budgets"]
    allowed = budgets["absolute"]+budgets["relative"]*abs(fd)
    return {"reverse": reverse.tolist(), "forward": forward_gradient.tolist(),
            "finite_difference": fd.tolist(), "allowed_error_per_coordinate": allowed.tolist(),
            "reverse_fd_absolute_error": abs(reverse-fd).tolist(),
            "reverse_forward_max_error": float(max(abs(reverse-forward_gradient))),
            "perturbations": perturbations,
            "pass": bool(np.all(abs(reverse-fd) <= allowed)
                         and np.all(abs(reverse-forward_gradient) <= allowed))}


def profile_check(model, theta, profile):
    start = time.perf_counter()
    states, jacobians, extrema, rejected = integrate(
        model, theta, profile, derivatives=profile["gradient"])
    if rejected is not None:
        return {"profile": profile, "clock_rejection": rejected, "pass": False}
    times = np.linspace(0, profile["duration"], profile["steps"]+1)
    reference = solve_ivp(lambda _, s: model.rhs(s, theta),
                          [0, profile["duration"]], model.initial(theta), t_eval=times,
                          **model.protocol["independent_solver"])
    absolute = model.absolute(states, theta)
    reference_absolute = model.absolute(reference.y.T, theta)
    error = np.max(abs(absolute-reference_absolute))
    _, x, h, z, *_ = model.components(states, theta, True)
    raw_states, _, raw_extrema, raw_rejected = integrate(model, theta, profile, clock=False)
    row = {"profile": profile, "clock_rejection": None,
           "times": times.tolist(), "coordinate_states": states.tolist(),
           "absolute_states": absolute.tolist(),
           "reference_absolute_states": reference_absolute.tolist(),
           "reference_success": bool(reference.success),
           "reference_function_evaluations": reference.nfev,
           "state_reference_max_error": float(error),
           "clock_stage_margin_range": extrema,
           "sampled_margin_range": [float(x.min()), float(x.max())],
           "sampled_recovery_range": [float(h.min()), float(h.max())],
           "sampled_adaptation_range": [float(z.min()), float(z.max())],
           "loss": float(model.loss(states[-1], theta)),
           "raw_control": {"complete": raw_rejected is None,
               "states": raw_states.tolist(), "accepted_stage_margin_range": raw_extrema,
               "rejected": raw_rejected,
               "is_exact_trajectory_crossing_proof": False}}
    if profile["gradient"]:
        row["gradient"] = gradient_check(model, theta, profile, states, jacobians)
    row["pass"] = bool(reference.success
        and error <= model.protocol["state_reference_absolute_budget"]
        and extrema[0] >= model.low and extrema[1] <= model.high
        and row.get("gradient", {"pass": True})["pass"])
    row["elapsed_seconds"] = time.perf_counter()-start
    return row


def isolated_check(model):
    p = model.protocol["isolated_clock_equivalence"]
    prior_path = HERE / "adaptive_cycle_reference_v4.json"
    prior = json.loads(prior_path.read_text())
    row = next(row for row in prior["rows"] if row["amplitude"] == p["amplitude"])
    prior_last = row["all_return_states"][-1]
    relative = [.05, prior_last[1], prior_last[2]]
    theta = np.array([0., p["adaptation_rate"], p["amplitude"]])
    initial = np.r_[model.initial(theta, relative=relative), 0.]

    def flow(_, state):
        x = model.margin(state[:1])
        q = (x-model.low)*(model.high-x)/(-model.low*model.high)
        return np.r_[model.rhs(state[:3], theta), q]

    def section(_, state):
        return model.margin(state[:1])[0]-.05

    section.direction = 1
    sol = solve_ivp(flow, [0, p["maximum_clock_time"]], initial,
                    dense_output=True, events=section, **model.protocol["independent_solver"])
    valid = np.flatnonzero(sol.t_events[0] > 1e-4)
    if not sol.success or not valid.size:
        return {"pass": False, "solver_success": bool(sol.success),
                "message": sol.message, "event_times": sol.t_events[0].tolist()}
    index = valid[0]
    period = sol.t_events[0][index]
    event_state = sol.y_events[0][index]
    times = np.linspace(0, period, p["comparison_points"])
    samples = sol.sol(times).T
    absolute = model.absolute(samples[:, :3], theta)

    def raw_section(_, state):
        b = model.boundary(state[2::3], theta)[0]["b"]
        return (state[0::3]-b)[0]-.05

    raw_section.direction = 1
    raw = solve_ivp(lambda _, state: model.rhs(state, theta, False),
                    [0, float(event_state[-1])+1.], model.initial(theta, False, relative),
                    dense_output=True, events=raw_section,
                    **model.protocol["independent_solver"])
    raw_valid = raw.t_events[0][raw.t_events[0] > 1e-4]
    reference = raw.sol(samples[:, -1]).T
    error = float(np.max(abs(absolute-reference)))
    return_time_error = abs(float(raw_valid[0]-event_state[-1])) if raw_valid.size else None
    return {"initial_prior_sha256": digest(prior_path),
            "prior_section": prior_last, "relative_initial": relative,
            "clock_period": float(period), "intrinsic_period": float(event_state[-1]),
            "raw_return_times": raw_valid.tolist(),
            "clock_return_map_hz": event_state[1:3].tolist(),
            "raw_return_map_hz": raw.y_events[0][-1, 1:3].tolist(),
            "same_intrinsic_time_state_max_error": error,
            "intrinsic_return_time_error": return_time_error,
            "clock_sample_times": times.tolist(), "clock_samples_with_intrinsic_time": samples.tolist(),
            "absolute_samples": absolute.tolist(), "raw_samples_at_intrinsic_times": reference.tolist(),
            "clock_function_evaluations": sol.nfev, "raw_function_evaluations": raw.nfev,
            "pass": bool(raw.success and error <= p["same_intrinsic_time_state_budget"]
                         and return_time_error is not None
                         and return_time_error <= p["intrinsic_return_time_budget"])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    model = BoundedClock()
    paths = [PROTOCOL, HERE / "bounded_clock.py", Path(__file__),
             HERE / "liquidity_field.py", HERE / "liquidity_field_table_v1.json"]
    result = {"schema": "hcsn-bounded-clock-v1", "protocol": model.protocol,
              "sources": {path.name: digest(path) for path in paths},
              "profiles": [], "failures": []}
    for profile in model.protocol["profiles"]:
        try:
            row = profile_check(model, np.array(model.protocol["theta"]), profile)
            result["profiles"].append(row)
            print(json.dumps({"duration": profile["duration"], "pass": row["pass"],
                              "state_error": row.get("state_reference_max_error"),
                              "raw_complete": row.get("raw_control", {}).get("complete")}), flush=True)
        except Exception as exc:
            result["failures"].append({"stage": "profile", "profile": profile,
                                       "error": type(exc).__name__+": "+str(exc)})
    try:
        result["isolated"] = isolated_check(model)
    except Exception as exc:
        result["failures"].append({"stage": "isolated", "error": type(exc).__name__+": "+str(exc)})
    result["pass"] = bool(not result["failures"]
        and len(result["profiles"]) == len(model.protocol["profiles"])
        and all(row["pass"] for row in result["profiles"])
        and result.get("isolated", {}).get("pass"))
    result["elapsed_seconds"] = time.perf_counter()-started
    result["runtime"] = {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"pass": result["pass"], "elapsed_seconds": result["elapsed_seconds"],
                      "failures": result["failures"]}), flush=True)


if __name__ == "__main__":
    main()
