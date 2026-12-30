"""Frozen trajectory, discrete-adjoint and independent solver comparisons."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from confinement import ConfinedFlow, MAX_STEP, restoring, source_manifest


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "reference"))
from bounded_clock import BoundedClock


def finite_record(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.bool_, np.integer, np.floating)):
        return value.item()
    raise TypeError(type(value).__name__)


def run_flow(model, theta, initial, duration, dt, tangent=False, pulse=None):
    steps = int(round(duration / dt))
    if abs(steps * dt - duration) > 1e-12:
        raise ValueError("duration must be a whole number of declared steps")
    state = np.array(initial, dtype=np.float64)
    indices = set(np.linspace(0, steps, min(501, steps + 1)).astype(int).tolist())
    times, states, linearizations = [0.0], [state.copy()], []
    sensitivity = np.zeros((state.size, 3))
    minima, maxima = state.copy(), state.copy()
    failure, completed = None, 0
    for step in range(steps):
        drive = np.zeros(model.cells)
        if pulse and pulse["start"] <= step * dt < pulse["end"]:
            drive[pulse["affected_cell"]] = pulse["amplitude"]
        try:
            next_state, a, b, stages = model.step(state, theta, dt, tangent, drive)
        except (ValueError, FloatingPointError) as error:
            failure = {"type": type(error).__name__, "message": str(error),
                       "accepted_time": step * dt, "last_accepted_state": state.tolist()}
            break
        stacked = np.stack(stages)
        minima, maxima = np.minimum(minima, stacked.min(0)), np.maximum(maxima, stacked.max(0))
        state = next_state
        completed = step + 1
        if tangent:
            sensitivity = a @ sensitivity + b
            linearizations.append((a, b))
        if completed in indices:
            times.append(completed * dt)
            states.append(state.copy())
    result = {"completed_steps": completed, "planned_steps": steps, "failure": failure,
              "times": np.array(times), "margin_states": np.array(states),
              "all_stage_minima": minima, "all_stage_maxima": maxima,
              "final_state": state, "loss": float(model.terminal_loss(state, theta))}
    if tangent and failure is None:
        cotangent, explicit = model.terminal_derivatives(state, theta)
        forward = cotangent @ sensitivity + explicit
        reverse = explicit.copy()
        for a, b in reversed(linearizations):
            reverse += cotangent @ b
            cotangent = cotangent @ a
        result.update(forward_gradient=forward, adjoint_gradient=reverse,
                      initial_cotangent=cotangent,
                      forward_adjoint_error=float(np.max(abs(forward - reverse))))
    return result


def clock_control(config, duration, pulse=None):
    clock = BoundedClock()
    theta = np.array(config["theta"], dtype=np.float64)
    state = clock.initial(theta)
    dt, steps = config["dt"], round(duration / config["dt"])
    indices = set(np.linspace(0, steps, min(501, steps + 1)).astype(int))
    samples, times = [clock.absolute(state, theta)], [0.0]
    minimum_q = np.full(2, np.inf)
    failure = None

    def rhs(current, drive):
        value = clock.rhs(current, theta)
        value[0::3] += clock.coordinate_rate * drive
        return value

    for step in range(steps):
        drive = np.zeros(2)
        if pulse and pulse["start"] <= step * dt < pulse["end"]:
            drive[pulse["affected_cell"]] = pulse["amplitude"]
        try:
            k1 = rhs(state, drive)
            k2 = rhs(state + dt * k1 / 2, drive)
            k3 = rhs(state + dt * k2 / 2, drive)
            k4 = rhs(state + dt * k3, drive)
            state = state + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
            x = clock.margin(state[0::3])
            q = (x - clock.low) * (clock.high - x) / (-clock.low * clock.high)
            minimum_q = np.minimum(minimum_q, q)
            if step + 1 in indices:
                samples.append(clock.absolute(state, theta))
                times.append((step + 1) * dt)
        except (ValueError, FloatingPointError) as error:
            failure = {"type": type(error).__name__, "message": str(error), "time": step * dt}
            break
    return {"times": np.array(times), "absolute_states": np.array(samples),
            "minimum_clock_by_cell": minimum_q, "failure": failure}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain prior experimental output")
    config_path = HERE / "protocol.json"
    config = json.loads(config_path.read_text())
    began = time.perf_counter()
    model, raw = ConfinedFlow(config["graph"]), ConfinedFlow(config["graph"], strength=0.0)
    theta = np.array(config["theta"], dtype=np.float64)
    initial = np.array(config["initial_margin_state"], dtype=np.float64)
    report = {"schema": "hcsn-inward-restoring-field-result-v1", "protocol": config,
              "protocol_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
              "sources": source_manifest(), "checks": {}, "profiles": [], "failures": [],
              "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                          "scipy": scipy.__version__, "platform": platform.platform(), "device": "CPU"}}
    report["sources"]["verification_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    def check(name, passed, **details):
        report["checks"][name] = {"pass": bool(passed), **details}

    def save():
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, default=finite_record, allow_nan=False) + "\n")

    rng = np.random.default_rng(config["probe_seed"])
    probes = rng.uniform(-1, 1, (97, 6))
    probes[:, 0::3] = rng.uniform(*config["protected_core"], (97, 2))
    probes[:, 1::3] = rng.uniform(0, 1.62, (97, 2))
    probes[:, 2::3] = rng.uniform(-2, .6, (97, 2))
    core_error = float(np.max(abs(model.rhs(probes, theta) - raw.rhs(probes, theta))))
    check("protected_core_same_vector_field", core_error <= config["core_field_absolute_budget"], max_error=core_error)
    joins = np.array([-1.0, -.12, .2, .3])
    epsilon = config["c1_probe_epsilon"]
    derivative_jumps = np.abs((restoring(joins + epsilon) - restoring(joins)) / epsilon
                              - (restoring(joins) - restoring(joins - epsilon)) / epsilon)
    check("restoring_c1_join_probe", np.max(derivative_jumps) < .001,
          finite_difference_derivative_jump=derivative_jumps)

    count = config["random_initial_states"]
    random_state = np.empty((count, 6))
    random_state[:, 0::3] = rng.uniform(-1, .3, (count, 2))
    random_state[:, 1::3] = rng.uniform(0, 1.62, (count, 2))
    random_state[:, 2::3] = rng.uniform(-2, .6, (count, 2))
    varied_theta = np.column_stack((rng.uniform(-.5, .5, count), rng.uniform(.3, 1.2, count),
                                   rng.uniform(-.00049, .00049, count)))
    random_drive = rng.uniform(-.05, .05, (count, 2))
    rand_min, rand_max = random_state.min(0), random_state.max(0)
    for _ in range(config["random_steps"]):
        random_state, _, _, stages = model.step(random_state, varied_theta, config["dt"], drive=random_drive)
        all_stages = np.stack(stages)
        rand_min = np.minimum(rand_min, all_stages.min((0, 1)))
        rand_max = np.maximum(rand_max, all_stages.max((0, 1)))
    lower, upper = np.tile([-1, 0, -2], 2), np.tile([.3, 1.62, .6], 2)
    check("finite_random_ssp_rectangle", np.all(rand_min >= lower) and np.all(rand_max <= upper),
          states=count, steps=config["random_steps"], minima=rand_min, maxima=rand_max)

    for duration in config["durations"]:
        tangent = duration in config["gradient_durations"]
        start = time.perf_counter()
        result = run_flow(model, theta, initial, duration, config["dt"], tangent)
        result["duration"] = duration
        reference = config["reference_solver"]
        solver = solve_ivp(lambda t, y: model.rhs(y, theta), (0, duration), initial,
                           t_eval=result["times"], **reference)
        result["reference_success"] = solver.success
        result["reference_message"] = solver.message
        if solver.success:
            result["reference_states"] = solver.y.T
            result["reference_max_absolute_error"] = float(abs(result["margin_states"] - solver.y.T).max())
        check(f"trajectory_{duration:g}", result["failure"] is None and solver.success
              and result["reference_max_absolute_error"] <= config["state_absolute_budget"],
              absolute_error=result.get("reference_max_absolute_error"))
        check(f"all_stages_in_rectangle_{duration:g}", np.all(result["all_stage_minima"] >= lower)
              and np.all(result["all_stage_maxima"] <= upper),
              minima=result["all_stage_minima"], maxima=result["all_stage_maxima"])
        if tangent and result["failure"] is None:
            fd, pairs = [], []
            for coordinate, delta in enumerate(config["finite_difference_steps"]):
                plus, minus = theta.copy(), theta.copy()
                plus[coordinate] += delta
                minus[coordinate] -= delta
                a = run_flow(model, plus, initial, duration, config["dt"])
                b = run_flow(model, minus, initial, duration, config["dt"])
                if a["failure"] or b["failure"]:
                    raise ValueError("finite-difference trajectory failed")
                pairs.append([a["loss"], b["loss"]])
                fd.append((a["loss"] - b["loss"]) / (2 * delta))
            fd = np.array(fd)
            error = abs(result["adjoint_gradient"] - fd)
            budget = config["gradient_budget"]
            result.update(finite_difference_gradient=fd, finite_difference_loss_pairs=pairs,
                          gradient_absolute_error=error)
            check(f"tangent_adjoint_{duration:g}", result["forward_adjoint_error"] <= config["tangent_adjoint_absolute_budget"],
                  error=result["forward_adjoint_error"])
            check(f"full_reintegration_gradient_{duration:g}", np.all(error <= budget["absolute"] + budget["relative"] * abs(fd)),
                  absolute_error=error, reference=fd)
        result["raw_control"] = run_flow(raw, theta, initial, duration, config["dt"])
        result["seconds_including_references"] = time.perf_counter() - start
        report["profiles"].append(result)
        save()
        print(json.dumps({"duration": duration, "error": result.get("reference_max_absolute_error"),
                          "gradient_error": result.get("gradient_absolute_error"),
                          "raw_failure": result["raw_control"]["failure"]}, default=finite_record), flush=True)

    duration = config["pulse"]["total_duration"]
    no_pulse = run_flow(model, theta, initial, duration, config["dt"])
    with_pulse = run_flow(model, theta, initial, duration, config["dt"], pulse=config["pulse"])
    clock_base, clock_pulse = clock_control(config, duration), clock_control(config, duration, config["pulse"])
    report["responsiveness"] = {
        "confined_no_pulse": no_pulse, "confined_pulse": with_pulse,
        "clock_no_pulse": clock_base, "clock_pulse": clock_pulse,
        "confined_max_absolute_response": float(abs(model.absolute(with_pulse["margin_states"], theta)
                                                     - model.absolute(no_pulse["margin_states"], theta)).max()),
        "clock_max_absolute_response": float(abs(clock_pulse["absolute_states"] - clock_base["absolute_states"]).max())}
    check("pulse_executions_finite", all(x["failure"] is None for x in (no_pulse, with_pulse, clock_base, clock_pulse)))

    orbit = config["orbit"]
    single, single_raw = ConfinedFlow([[0.0]]), ConfinedFlow([[0.0]], strength=0.0)
    orbit_initial, orbit_theta = np.array(orbit["initial_margin_state"]), np.array(orbit["theta"])
    solver = config["reference_solver"]
    times = np.linspace(0, orbit["duration"], 501)
    original = solve_ivp(lambda t, y: single_raw.rhs(y, orbit_theta), (0, times[-1]), orbit_initial, t_eval=times, **solver)
    confined = solve_ivp(lambda t, y: single.rhs(y, orbit_theta), (0, times[-1]), orbit_initial, t_eval=times, **solver)
    orbit_error = float(abs(original.y - confined.y).max())
    orbit_range = [float(original.y[0].min()), float(original.y[0].max())]
    report["orbit"] = {"times": times, "raw_states": original.y.T, "confined_states": confined.y.T,
                       "max_error": orbit_error, "sampled_margin_range": orbit_range}
    check("finite_core_orbit_unchanged", original.success and confined.success and orbit_error <= 1e-11
          and orbit_range[0] > config["protected_core"][0] and orbit_range[1] < config["protected_core"][1],
          max_error=orbit_error, sampled_margin_range=orbit_range)
    report["pass"] = all(item["pass"] for item in report["checks"].values())
    report["elapsed_seconds"] = time.perf_counter() - began
    save()
    print(json.dumps({"pass": report["pass"], "checks": report["checks"],
                      "elapsed_seconds": report["elapsed_seconds"]}, default=finite_record), flush=True)
    if not report["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
