"""Frozen first-event discrete-adjoint learning study, with failure receipts."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from event_time_learning import EventTask, aggregate, objective, event_gradient_check


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = Path(__file__).with_name("event_time_protocol_v1.json")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_new(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False)+"\n")


def train(task, initial, initial_objective, drives, targets, checkpoint):
    spec = task.protocol["optimizer"]
    gain, current = initial, initial_objective
    history, exhausted = [], False
    for iteration in range(1, spec["outer_iterations"]+1):
        task.check_budget()
        began = time.perf_counter()
        gradient = current["gradient"]
        projected_norm = abs(gain-float(np.clip(gain-gradient, *spec["gain_box"])))
        record = {"iteration": iteration, "gain_before": gain, "loss_before": current["loss"],
                  "adjoint_loss_gradient": gradient, "projected_gradient_norm": projected_norm,
                  "trials": [], "accepted": False, "stationary_noop": False}
        if projected_norm <= spec["stationary_tolerance"]:
            record["stationary_noop"] = True
        else:
            for attempt in range(spec["maximum_backtracks"]):
                step = spec["initial_step"]*spec["shrink"]**attempt
                candidate = float(np.clip(gain-step*gradient, *spec["gain_box"]))
                displacement = candidate-gain
                trial = {"attempt": attempt+1, "step_size": step, "candidate_gain": candidate,
                         "actual_projected_displacement": displacement}
                if displacement*gradient >= 0:
                    trial.update(accepted=False, reason="projected direction is not strict descent")
                    record["trials"].append(trial)
                    checkpoint("armijo_trial", {"iteration": iteration, **trial})
                    continue
                proposed = objective(task, candidate, drives, targets, False)
                threshold = current["loss"]+spec["armijo"]*gradient*displacement
                accepted = bool(proposed["valid"] and proposed["loss"] <= threshold)
                trial.update(accepted=accepted, armijo_upper_loss=threshold, objective=proposed)
                record["trials"].append(trial)
                checkpoint("armijo_trial", {"iteration": iteration, **trial})
                if accepted:
                    differentiated = objective(task, candidate, drives, targets, True)
                    checkpoint("accepted_actual_adjoint_replay", {"iteration": iteration, "gain": candidate,
                                                                   "objective": differentiated})
                    if (not differentiated["valid"]
                            or abs(differentiated["loss"]-proposed["loss"]) > spec["recomputed_loss_tolerance"]
                            or any(a["left_step"] != b["left_step"] for a, b in
                                   zip(differentiated["events"], proposed["events"]))):
                        raise ValueError("accepted value and actual derivative replay disagree")
                    gain, current = candidate, differentiated
                    record["accepted"] = True
                    break
            if not record["accepted"]:
                exhausted = True
        record.update(gain_after=gain, loss_after=current["loss"], objective_after=current,
                      elapsed_seconds=time.perf_counter()-began)
        history.append(record)
        checkpoint("training_iteration", record)
        if exhausted:
            break
    return {"gain": gain, "objective": current, "history": history,
            "iterations_completed": len(history), "line_search_exhausted": exhausted}


def continuous_reference(task, gain, drive, refined):
    """Tight double-precision continuous flow, bracketed without an event API."""
    task.check_budget()
    spec = task.protocol["continuous_reference"]["refined" if refined else "ordinary"]
    theta, initial = task.theta(gain), task.initial(gain)
    calls = 0
    def rhs(t, state):
        nonlocal calls
        calls += 1
        task.continuous_rhs_calls += 1
        if calls % 64 == 0:
            task.check_budget()
        return task.flow.rhs(state, theta, drive)
    solution = solve_ivp(rhs, (0., task.protocol["maximum_steps"]*task.protocol["dt"]),
                         initial, dense_output=True, **spec)
    if not solution.success:
        raise RuntimeError(solution.message)
    brackets = np.flatnonzero((solution.y[0, :-1] > 0) & (solution.y[0, 1:] <= 0))
    if not len(brackets):
        return {"event_found": False, "gain": gain, "drive": drive, "solver": spec,
                "rhs_calls": calls, "reason": "no downward bracket on accepted continuous-reference nodes"}
    index = int(brackets[0])
    lower, upper = float(solution.t[index]), float(solution.t[index+1])
    root = brentq(lambda t: float(solution.sol(t)[0]), lower, upper, xtol=5e-15, rtol=1e-15)
    state = solution.sol(root)
    speed = float(rhs(root, state)[0])
    return {"event_found": True, "gain": gain, "drive": drive, "event_time": root,
            "bracket": [lower, upper], "event_state": state.tolist(), "margin_speed": speed,
            "qualified": bool(speed <= -task.protocol["minimum_downward_speed"]),
            "solver": spec, "rhs_calls": calls,
            "scope": "Tight binary64 continuous N6 field reference; not the trained discrete interpolation and not an interval event enclosure."}


def run(protocol, directory, checkpoint, started):
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen event source changed: "+name)
    if (protocol["graph"] != [[1.]] or protocol["maximum_steps"] != 512
            or protocol["dt"] != 1/128 or protocol["optimizer"]["outer_iterations"] != 16):
        raise ValueError("fixed single-cell event task identity")
    task = EventTask(protocol, started)
    initial = task.initial_record()
    save_new(directory/"physical_initial.json", initial)
    checkpoint("physical_initial", initial)
    training_drives, heldout_drives = protocol["training_drives"], protocol["heldout_drives"]
    teacher_gain, initial_gain = protocol["teacher_gain"], protocol["initial_gain"]
    # Only training inputs and labels are accessed before the fixed optimization.
    targets = [task.rollout(teacher_gain, drive, False) for drive in training_drives]
    save_new(directory/"training_targets.json", targets)
    checkpoint("training_targets", targets)
    if not all(row["qualified"] for row in targets):
        raise ValueError("a frozen teacher training event is absent or unqualified")
    target_times = [row["event_time"] for row in targets]
    preflight = []
    for gain_name, gain in (("initial", initial_gain), ("teacher", teacher_gain)):
        for index, drive in enumerate(training_drives):
            row = event_gradient_check(task, gain, drive)
            preflight.append(row)
            save_new(directory/f"gradient_train_{gain_name}_{index}.json", row)
            checkpoint("training_event_gradient_check", row)
    if not all(row["pass"] for row in preflight):
        raise ValueError("frozen training-event derivative check failed")
    baseline_events = [row["center"] for row in preflight if row["gain"] == initial_gain]
    baseline = aggregate(baseline_events, target_times, True)
    perturbed_losses = []
    for index in range(4):
        events = [row["perturbations"][index] for row in preflight if row["gain"] == initial_gain]
        perturbed_losses.append(aggregate(events, target_times, False)["loss"])
    step = protocol["gradient_check"]["step"]
    loss_fd = (perturbed_losses[0]-8*perturbed_losses[1]+8*perturbed_losses[2]-perturbed_losses[3])/(12*step)
    loss_gradient_error = abs(loss_fd-baseline["gradient"])
    if loss_gradient_error > protocol["gradient_check"]["loss_gradient_absolute_tolerance"]:
        raise ValueError("initial event-loss derivative check failed")
    save_new(directory/"baseline_training.json", {"objective": baseline,
             "loss_fourth_order_derivative": loss_fd, "loss_gradient_absolute_error": loss_gradient_error})
    checkpoint("before_fixed_training", {"gain": initial_gain, "loss": baseline["loss"],
                                        "gradient": baseline["gradient"], "counters": task.counters()})
    training_started = time.perf_counter()
    trained = train(task, initial_gain, baseline, training_drives, target_times, checkpoint)
    training_seconds = time.perf_counter()-training_started
    save_new(directory/"training_result.json", trained)
    counters_after_training = task.counters()
    gain = trained["gain"]
    # All heldout labels, predictions, and gradient checks start after training.
    heldout_targets = [task.rollout(teacher_gain, drive, False) for drive in heldout_drives]
    save_new(directory/"heldout_targets.json", heldout_targets)
    if not all(row["qualified"] for row in heldout_targets):
        raise ValueError("a frozen heldout teacher event is absent or unqualified")
    heldout_times = [row["event_time"] for row in heldout_targets]
    heldout_initial = objective(task, initial_gain, heldout_drives, heldout_times, False)
    heldout_final = objective(task, gain, heldout_drives, heldout_times, True)
    postflight = []
    for gain_name, checked_gain in (("initial", initial_gain), ("teacher", teacher_gain)):
        for index, drive in enumerate(heldout_drives):
            row = event_gradient_check(task, checked_gain, drive)
            postflight.append(row)
            save_new(directory/f"gradient_heldout_{gain_name}_{index}.json", row)
            checkpoint("heldout_event_gradient_check_after_training", row)
    discrete = {"training_targets": targets, "heldout_targets": heldout_targets,
                "initial_training": baseline, "final_training": trained["objective"],
                "initial_heldout": heldout_initial, "final_heldout": heldout_final}
    save_new(directory/"discrete_event_results.json", discrete)
    counters_before_continuous = task.counters()
    continuous = []
    for parameter_name, checked_gain in (("teacher", teacher_gain), ("final", gain)):
        event_records = (targets+heldout_targets if parameter_name == "teacher" else
                         trained["objective"]["events"]+heldout_final["events"])
        for index, (drive, discrete_event) in enumerate(zip(training_drives+heldout_drives, event_records)):
            ordinary = continuous_reference(task, checked_gain, drive, False)
            refined = continuous_reference(task, checked_gain, drive, True)
            qualified = (ordinary.get("qualified", False) and refined.get("qualified", False))
            refinement_error = abs(ordinary["event_time"]-refined["event_time"]) if qualified else None
            integration_error = abs(discrete_event["event_time"]-refined["event_time"]) if qualified and discrete_event["qualified"] else None
            row = {"parameter_policy": parameter_name, "input_index": index, "drive": drive,
                   "ordinary": ordinary, "refined": refined,
                   "reference_refinement_error": refinement_error,
                   "discrete_interpolation_vs_continuous_error": integration_error,
                   "pass": bool(qualified and refinement_error <= protocol["continuous_reference"]["refinement_error_max"]
                                and integration_error is not None and integration_error <= protocol["continuous_reference"]["discrete_time_error_max"])}
            continuous.append(row)
            save_new(directory/f"continuous_{parameter_name}_{index}.json", row)
            checkpoint("continuous_reference_after_training", row)
    final_train, final_heldout = trained["objective"], heldout_final
    gates = protocol["quality"]
    ratio = final_train["loss"]/baseline["loss"] if baseline["loss"] > 0 else 0.
    checks = {
        "training_event_gradients": all(row["pass"] for row in preflight),
        "heldout_event_gradients_after_training": all(row["pass"] for row in postflight),
        "all_visited_event_adjoint_forward_agreement": counters_before_continuous["maximum_event_adjoint_forward_error"]
            <= protocol["gradient_check"]["adjoint_forward_absolute_tolerance"],
        "initial_loss_gradient": loss_gradient_error <= protocol["gradient_check"]["loss_gradient_absolute_tolerance"],
        "all_fixed_outer_iterations_completed": trained["iterations_completed"] == protocol["optimizer"]["outer_iterations"],
        "armijo_not_exhausted": not trained["line_search_exhausted"],
        "accepted_training_losses_monotone": all(row["loss_after"] <= row["loss_before"]+1e-15 for row in trained["history"]),
        "final_training_events_qualified": final_train["valid"],
        "final_heldout_events_qualified": final_heldout["valid"],
        "training_event_rmse": final_train["valid"] and final_train["rmse"] <= gates["training_rmse_max"],
        "heldout_event_rmse": final_heldout["valid"] and final_heldout["rmse"] <= gates["heldout_rmse_max"],
        "training_loss_fraction": ratio <= gates["training_loss_fraction_max"],
        "gain_recovery": abs(gain-teacher_gain) <= gates["gain_absolute_error_max"],
        "separate_continuous_reference_checks": all(row["pass"] for row in continuous)}
    result = {"schema": "hcsn-first-event-discrete-adjoint-learning-result-v1",
              "protocol_sha256": sha(PROTOCOL), "source_sha256": protocol["source_sha256"],
              "complete": True, "all_pass": bool(all(checks.values())), "checks": checks,
              "teacher_gain": teacher_gain, "initial_gain": initial_gain, "final_gain": gain,
              "gain_absolute_error": abs(gain-teacher_gain), "initial": initial,
              "initial_training_rmse": baseline["rmse"], "final_training_rmse": final_train["rmse"],
              "initial_heldout_rmse": heldout_initial.get("rmse"),
              "final_heldout_rmse": final_heldout.get("rmse"), "training_loss_fraction": ratio,
              "training_seconds": training_seconds, "study_seconds": time.perf_counter()-started,
              "training": trained, "discrete": discrete, "continuous": continuous,
              "training_event_derivative_checks": preflight, "heldout_event_derivative_checks_after_training": postflight,
              "initial_loss_gradient_error": loss_gradient_error,
              "counters_after_training": counters_after_training,
              "counters_before_continuous_reference": counters_before_continuous, "counters_final": task.counters(),
              "scope": protocol["scope"], "speed_comparison_performed": False,
              "continuous_event_gradient_used_for_training": False, "heldout_used_for_optimization": False}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    protocol = json.loads(PROTOCOL.read_text())
    args.output_dir.mkdir(parents=True, exist_ok=False)
    progress = args.output_dir/"progress.jsonl"
    with progress.open("x"):
        pass
    def checkpoint(event, content):
        with progress.open("a") as stream:
            stream.write(json.dumps({"event": event, "content": content}, allow_nan=False)+"\n")
            stream.flush()
        print(json.dumps({"event": event, "seconds": time.perf_counter()-started}), flush=True)
    save_new(args.output_dir/"execution_start.json",
             {"schema": "hcsn-first-event-start-v1", "protocol_sha256": sha(PROTOCOL),
              "source_sha256": protocol["source_sha256"],
              "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__})
    try:
        result = run(protocol, args.output_dir, checkpoint, started)
    except Exception as error:
        result = {"schema": "hcsn-first-event-discrete-adjoint-learning-result-v1", "complete": False,
                  "all_pass": False, "error_type": type(error).__name__, "error": str(error),
                  "traceback": traceback.format_exc(), "protocol_sha256": sha(PROTOCOL),
                  "source_sha256": protocol["source_sha256"], "study_seconds": time.perf_counter()-started}
    result["output_files_sha256"] = {path.name: sha(path) for path in args.output_dir.iterdir() if path.is_file()}
    save_new(args.output_dir/"summary.json", result)
    print(json.dumps({key: result.get(key) for key in ("complete", "all_pass", "checks", "error",
                      "final_gain", "final_training_rmse", "final_heldout_rmse", "study_seconds")}), flush=True)
    if not result["all_pass"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
