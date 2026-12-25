"""Predeclared upward-crossing sensitivity check for the frozen oscillator.

All trajectories use the same fixed initial condition and event index. The
terminal event stops each solve early; no event is replaced after inspection.
"""
import hashlib
import importlib.util
import json
import platform
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import solve_ivp

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_model(protocol):
    for name, expected in protocol["source_sha256"].items():
        if digest(PARENT/name) != expected:
            raise ValueError("frozen source changed: " + name)
    if digest(Path(__file__)) != protocol["runner_sha256"]:
        raise ValueError("frozen event runner changed")
    source = PARENT/protocol["model_source"]
    spec = importlib.util.spec_from_file_location("frozen_event_oscillator", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    model = module.AutonomousOscillator()
    if not np.array_equal(model.initial(), np.array(protocol["initial_state"])):
        raise ValueError("initial state disagrees with oscillator protocol")
    if model.section != protocol["event"]["margin_section"]:
        raise ValueError("section disagrees with oscillator protocol")
    return model


class RHSBudgetExceeded(RuntimeError):
    pass


def integrate(model, protocol, theta, tangent, label):
    cfg, event_cfg = protocol["solver"], protocol["event"]
    stats = {"rhs_evaluations": 0, "event_evaluations": 0}
    initial = np.array(protocol["initial_state"], dtype=np.float64)
    start = np.concatenate((initial, np.zeros(4))) if tangent else initial
    latest = {}

    def rhs(t, state):
        if stats["rhs_evaluations"] >= cfg["rhs_budget_per_integration"]:
            raise RHSBudgetExceeded("predeclared RHS evaluation budget exhausted")
        stats["rhs_evaluations"] += 1
        latest.update(time=float(t), state=state[:2].tolist())
        if not tangent:
            return model.rhs(state, *theta)
        field, jacobian, parameters = model.derivatives(state[:2], *theta)
        sensitivity = state[2:].reshape(2, 2)
        return np.concatenate((field, (jacobian@sensitivity+parameters).ravel()))

    def event(t, state):
        stats["event_evaluations"] += 1
        return state[0]-event_cfg["margin_section"]

    event.direction = event_cfg["direction"]
    event.terminal = event_cfg["index"]
    record = {"label": label, "theta_gain_epsilon": list(map(float, theta)),
              "tangent": tangent, "initial_state": initial.tolist()}
    started = time.perf_counter()
    try:
        solution = solve_ivp(rhs, (0., cfg["maximum_time"]), start,
                             method=cfg["method"], rtol=cfg["rtol"], atol=cfg["atol"],
                             max_step=cfg["max_step"], events=event)
        times = solution.t_events[0]
        event_states = solution.y_events[0]
        velocities = [float(model.rhs(y[:2], *theta)[0]) for y in event_states]
        found = solution.success and len(times) == event_cfg["index"]
        record.update(solver_success=bool(solution.success), solver_status=int(solution.status),
                      solver_message=solution.message, accepted_steps=len(solution.t)-1,
                      event_times=times.tolist(), event_states=[y[:2].tolist() for y in event_states],
                      event_velocities=velocities, event_found=bool(found),
                      terminal_time=float(solution.t[-1]))
        if found:
            state = event_states[-1]
            field = model.rhs(state[:2], *theta)
            velocity = float(field[0])
            record.update(event_time=float(times[-1]), event_velocity=velocity,
                          transverse=bool(velocity >= event_cfg["minimum_positive_velocity"]))
            if tangent and record["transverse"]:
                sensitivity = state[2:].reshape(2, 2)
                derivative = -sensitivity[0]/velocity
                event_state_derivative = sensitivity+np.outer(field, derivative)
                record.update(fixed_time_state_sensitivity=sensitivity.tolist(),
                              event_time_derivative=derivative.tolist(),
                              moving_event_state_derivative=event_state_derivative.tolist(),
                              normal_consistency_error=float(abs(event_state_derivative[0]).max()))
        else:
            record["failure"] = "predeclared event absent or solver failed; event index unchanged"
    except (ValueError, RuntimeError, FloatingPointError, OverflowError) as exc:
        record.update(event_found=False, failure=type(exc).__name__+": "+str(exc),
                      last_rhs_evaluation=latest)
    record.update(stats, elapsed_seconds=time.perf_counter()-started)
    return record


def main():
    path = HERE/"protocol_v1.json"
    protocol = json.loads(path.read_text())
    model = load_model(protocol)
    theta = np.array(protocol["parameters"]["values"], dtype=np.float64)
    result = {"schema": "hcsn-fixed-event-sensitivity-v1", "scope": protocol["scope"],
              "protocol_sha256": digest(path), "runner_sha256": digest(Path(__file__)),
              "source_sha256": protocol["source_sha256"],
              "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
              "records": [], "comparisons": []}
    output = HERE/"RESULTS.json"

    def save():
        output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")

    baseline = integrate(model, protocol, theta, True, "baseline_tangent")
    result["records"].append(baseline)
    save()
    if not baseline.get("event_found") or not baseline.get("transverse"):
        result["status"] = "not_qualified_baseline_event_missing_or_nontransverse"
        result["finite_difference_status"] = "not_run_under_frozen_baseline_gate"
        save()
        print(result["status"])
        return
    reference = integrate(model, protocol, theta, False, "baseline_primal")
    result["records"].append(reference)
    save()
    if not reference.get("event_found") or not reference.get("transverse"):
        result["status"] = "not_qualified_primal_reference_missing_or_nontransverse"
        save()
        print(result["status"])
        return
    result["baseline_event_time_difference"] = abs(reference["event_time"]-baseline["event_time"])
    rules = protocol["qualification"]
    tangent = baseline["event_time_derivative"]
    for axis, name in enumerate(protocol["parameters"]["names"]):
        for step in protocol["finite_difference_steps"][name]:
            pair = []
            for sign in (-1, 1):
                shifted = theta.copy(); shifted[axis] += sign*step
                record = integrate(model, protocol, shifted, False, f"{name}_h{step:g}_{sign:+d}")
                result["records"].append(record)
                pair.append(record)
                save()
            comparison = {"parameter": name, "step": step, "tangent": tangent[axis]}
            if all(r.get("event_found") and r.get("transverse") for r in pair):
                fd = (pair[1]["event_time"]-pair[0]["event_time"])/(2*step)
                error = abs(fd-tangent[axis])
                tolerance = rules["derivative_absolute"]+rules["derivative_relative"]*abs(tangent[axis])
                comparison.update(central_difference=fd, absolute_error=error,
                                  scaled_error=error/max(1., abs(tangent[axis])), tolerance=tolerance,
                                  within_derivative_tolerance=bool(error <= tolerance), status="evaluated")
            else:
                comparison.update(status="missing_or_nontransverse_event", within_derivative_tolerance=False)
            result["comparisons"].append(comparison)
            save()
    result["parameter_qualification"] = {}
    for name in protocol["parameters"]["names"]:
        rows = [r for r in result["comparisons"] if r["parameter"] == name]
        valid = all(r["status"] == "evaluated" for r in rows)
        rates = []
        if valid:
            for left, right in zip(rows[:-1], rows[1:]):
                rates.append(float(np.log(left["absolute_error"]/right["absolute_error"])/np.log(left["step"]/right["step"]))
                             if min(left["absolute_error"], right["absolute_error"]) > 0 else None)
        improved = valid and rows[-1]["absolute_error"] < rows[0]["absolute_error"]
        result["parameter_qualification"][name] = {"all_predeclared_events_present_and_transverse": valid,
            "finest_step_within_tolerance": rows[-1]["within_derivative_tolerance"],
            "error_decreases_coarse_to_fine": bool(improved), "observed_orders": rates,
            "qualified": bool(valid and improved and rows[-1]["within_derivative_tolerance"])}
    baseline_pass = result["baseline_event_time_difference"] <= rules["baseline_time_absolute"]
    result["baseline_time_qualified"] = bool(baseline_pass)
    result["status"] = "qualified_for_this_fixed_event" if baseline_pass and all(
        r["qualified"] for r in result["parameter_qualification"].values()) else "not_qualified"
    save()
    print(json.dumps({"status": result["status"], "baseline_time": baseline["event_time"],
                      "tangent": tangent, "qualification": result["parameter_qualification"]}))


if __name__ == "__main__":
    main()
