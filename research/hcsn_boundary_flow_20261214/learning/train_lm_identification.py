"""Fixed-budget three-parameter LM using analytic forward sensitivities.

Torch is used only for the common no-grad teacher. All student derivatives are
the independent NumPy implementation; rejected candidates are timed and kept.
"""
import time
ENTRY_TIME = time.perf_counter()
import os
for _thread_variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                         "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_thread_variable] = "1"
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import traceback

import numpy as np
from independent_review import IndependentField
from replay_system_identification import panel_observations, metrics
from train_system_identification import observations as torch_observations, raw_parameters
from torch_crosscheck import TorchFlow, torch

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def physical(raw):
    sigmoid = np.exp(-np.logaddexp(0., -raw[1:]))
    theta = np.array([.5 * np.tanh(raw[0]), .3 + .9 * sigmoid[0], .00049 * sigmoid[1]])
    derivative = np.array([.5 * (1 - np.tanh(raw[0])**2),
                           .9 * sigmoid[0] * (1 - sigmoid[0]),
                           .00049 * sigmoid[1] * (1 - sigmoid[1])])
    assert np.isfinite(theta).all() and np.isfinite(derivative).all()
    assert abs(theta[0]) <= .5 and .3 <= theta[1] <= 1.2 and abs(theta[2]) <= .00049
    return theta, derivative


class Objective:
    def __init__(self, field, protocol, targets):
        self.field, self.protocol, self.targets = field, protocol, targets
        self.calls = 0
        self.scalar_trajectory_count = 0

    def evaluate(self, raw, name, panel=None):
        panel = panel or self.protocol["panels"][name]
        theta, chain = physical(raw)
        observed, sensitivity = panel_observations(self.field, panel, theta, self.protocol)
        self.calls += 1
        self.scalar_trajectory_count += len(panel["physical_initial_state"])
        target = self.targets[name]
        scales = np.asarray(self.protocol["channel_scales"] * self.field.graph.shape[0])
        residual = (observed - target) / scales
        derivatives = sensitivity / scales[:, None]
        residual = residual.ravel() / np.sqrt(observed.size)
        derivatives = derivatives.reshape(-1, 4) / np.sqrt(observed.size)
        jacobian = derivatives[:, :3] * chain[None]
        assert np.isfinite(residual).all() and np.isfinite(jacobian).all()
        return {"mse": float(residual @ residual), "residual": residual, "jacobian": jacobian,
                "initial_a_gradient": float(2 * residual @ derivatives[:, 3]),
                "metrics": metrics(observed, target, self.protocol)}


def initial_gradient_check(objective, raw, current, protocol):
    check = protocol["gradient_check"]
    gradient = 2 * current["jacobian"].T @ current["residual"]
    records = []
    for index in range(3):
        step = check["raw_parameter_step"]
        plus, minus = raw.copy(), raw.copy()
        plus[index] += step
        minus[index] -= step
        finite = (objective.evaluate(plus, "train")["mse"] - objective.evaluate(minus, "train")["mse"]) / (2 * step)
        records.append({"coordinate": "raw_parameter_" + str(index),
                        "analytic_forward": float(gradient[index]), "central_difference": float(finite)})
    row, column = check["absolute_initial_flat_index"]
    step = check["physical_initial_step"]
    panel = protocol["panels"]["train"]
    plus, minus = dict(panel), dict(panel)
    plus["physical_initial_state"] = np.array(panel["physical_initial_state"]).copy()
    minus["physical_initial_state"] = np.array(panel["physical_initial_state"]).copy()
    plus["physical_initial_state"][row, column] += step
    minus["physical_initial_state"][row, column] -= step
    finite = (objective.evaluate(raw, "train", plus)["mse"] - objective.evaluate(raw, "train", minus)["mse"]) / (2 * step)
    records.append({"coordinate": "fixed_physical_initial_a_0_0",
                    "analytic_forward": current["initial_a_gradient"], "central_difference": float(finite)})
    for row in records:
        row["absolute_difference"] = abs(row["analytic_forward"] - row["central_difference"])
        row["budget"] = check["absolute_tolerance"] + check["relative_tolerance"] * abs(row["central_difference"])
        row["pass"] = row["absolute_difference"] <= row["budget"]
    return {"pass": all(row["pass"] for row in records), "records": records,
            "fixed_physical_initial_and_all_observation_chains_included": True}


def optimize(objective, raw, current, specification, started, checkpoint):
    damping = specification["initial_damping"]
    history = []
    for iteration in range(specification["outer_iterations"]):
        if time.perf_counter() - started > specification["time_budget_seconds"]:
            break
        iteration_started = time.perf_counter()
        calls_before = objective.calls
        jacobian, residual = current["jacobian"], current["residual"]
        normal, gradient = jacobian.T @ jacobian, jacobian.T @ residual
        before_loss, damping_before = current["mse"], damping
        trials, accepted, no_op = [], False, False
        if np.max(np.abs(gradient)) <= specification["half_gradient_infinity_noop_tolerance"]:
            no_op = True
        else:
            diagonal = np.maximum(np.diag(normal), specification["normal_diagonal_floor"])
            for attempt in range(specification["maximum_damping_attempts_per_iteration"]):
                direction = np.linalg.solve(normal + damping * np.diag(diagonal), -gradient)
                assert np.isfinite(direction).all()
                norm = np.linalg.norm(direction)
                if norm > specification["raw_direction_l2_cap"]:
                    direction *= specification["raw_direction_l2_cap"] / norm
                predicted = float(-2 * gradient @ direction)
                assert predicted > 0
                for scale in specification["fixed_line_search_scales"]:
                    if time.perf_counter() - started > specification["time_budget_seconds"]:
                        break
                    candidate_raw = raw + scale * direction
                    trial_started = time.perf_counter()
                    candidate = objective.evaluate(candidate_raw, "train")
                    threshold = before_loss - specification["armijo_coefficient"] * scale * predicted
                    passed = candidate["mse"] <= threshold
                    trials.append({"damping_attempt": attempt + 1, "damping": damping,
                                   "line_scale": scale, "theta": physical(candidate_raw)[0].tolist(),
                                   "train_mse": candidate["mse"], "acceptance_threshold": threshold,
                                   "accepted": bool(passed),
                                   "seconds_including_derivatives": time.perf_counter() - trial_started})
                    if passed:
                        raw, current, accepted = candidate_raw, candidate, True
                        damping = max(specification["damping_min"], damping * specification["damping_after_accept_factor"])
                        break
                if accepted or time.perf_counter() - started > specification["time_budget_seconds"]:
                    break
                damping = min(specification["damping_max"], damping * specification["damping_after_reject_factor"])
        record = {"outer_iteration": iteration + 1, "pre_update_train_mse": before_loss,
                  "post_update_train_mse": current["mse"], "post_update_theta": physical(raw)[0].tolist(),
                  "half_gradient_infinity": float(np.max(np.abs(gradient))),
                  "damping_before": damping_before, "damping_after": damping,
                  "accepted_update": accepted, "finite_stationary_noop": no_op,
                  "retained_original_parameters": not accepted, "trials": trials,
                  "candidate_evaluations_including_derivatives": objective.calls - calls_before,
                  "iteration_seconds": time.perf_counter() - iteration_started,
                  "elapsed_seconds": time.perf_counter() - started}
        history.append(record)
        checkpoint("lm_iteration", record)
    return raw, current, history


def run(args, checkpoint):
    started = min(ENTRY_TIME, getattr(args, "payload_started", ENTRY_TIME))
    spec = json.loads(args.lm_protocol.read_text())
    protocol = json.loads(args.protocol.read_text())
    assert spec["frozen_before_lm_execution"] and spec["outer_iterations"] == 16
    for name, digest in spec["source_sha256"].items():
        assert sha(HERE / name) == digest
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    teacher_flow = TorchFlow(args.table, protocol["graph"], "cpu")
    raw = np.asarray(raw_parameters(protocol["student_initial_theta"]))
    result = {"schema": "hcsn-lm-identification-result-v1", "uses_backpropagation": False,
              "uses_forward_derivatives": True, "trainable_shared_parameters": 3,
              "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                          "torch": torch.__version__, "device": "cpu", "dtype": "float64",
                          "torch_threads": torch.get_num_threads(),
                          "thread_environment": {key: os.environ[key] for key in
                              ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}},
              "source_sha256": {"lm_script": sha(__file__), "lm_protocol": sha(args.lm_protocol),
                                 "base_protocol": sha(args.protocol), "table": sha(args.table)},
              "teacher_theta": protocol["teacher_theta"], "student_initial_theta": physical(raw)[0].tolist(),
              "timings_seconds": {}, "scope": spec["scope"], "comparison_policy": spec["comparison_policy"]}
    checkpoint("setup", {"runtime": result["runtime"], "source_sha256": result["source_sha256"]})
    stage = time.perf_counter()
    targets = {}
    with torch.no_grad():
        theta = teacher_flow.tensor(protocol["teacher_theta"])
        for name, panel in protocol["panels"].items():
            initial = teacher_flow.tensor(panel["physical_initial_state"])
            drive = teacher_flow.tensor(panel["drive_by_step"])
            targets[name] = torch_observations(teacher_flow, theta, initial, drive, protocol).numpy()
    result["timings_seconds"]["teacher_generation"] = time.perf_counter() - stage
    result["teacher_observation_sha256"] = {name: hashlib.sha256(target.tobytes()).hexdigest() for name, target in targets.items()}
    field = IndependentField(args.table, protocol["graph"], 4.)
    objective = Objective(field, protocol, targets)
    stage = time.perf_counter()
    current = objective.evaluate(raw, "train")
    heldout = objective.evaluate(raw, "heldout")
    result["baseline"] = {"train": current["metrics"], "heldout": heldout["metrics"]}
    result["gradient_check"] = initial_gradient_check(objective, raw, current, protocol)
    result["timings_seconds"]["baseline_and_gradient_checks"] = time.perf_counter() - stage
    checkpoint("before_training", {"baseline": result["baseline"], "gradient_check": result["gradient_check"]})
    assert result["gradient_check"]["pass"]
    stage = time.perf_counter()
    raw, current, history = optimize(objective, raw, current, spec, started, checkpoint)
    result["timings_seconds"]["lm_optimizer_including_all_candidates"] = time.perf_counter() - stage
    result["history"] = history
    stage = time.perf_counter()
    result["final"] = {name: objective.evaluate(raw, name)["metrics"] for name in protocol["panels"]}
    result["timings_seconds"]["final_training_and_heldout_evaluation"] = time.perf_counter() - stage
    result["student_final_theta"] = physical(raw)[0].tolist()
    result["parameter_absolute_errors"] = np.abs(physical(raw)[0] - protocol["teacher_theta"]).tolist()
    result["outer_iterations_completed"] = len(history)
    result["accepted_updates"] = sum(row["accepted_update"] for row in history)
    result["candidate_evaluations"] = sum(len(row["trials"]) for row in history)
    result["rejected_candidates"] = sum(not trial["accepted"] for row in history for trial in row["trials"])
    result["total_numpy_objective_and_derivative_evaluations"] = objective.calls
    result["numpy_single_trajectory_evaluations"] = objective.scalar_trajectory_count
    result["numpy_rhs_evaluations_with_derivatives"] = objective.scalar_trajectory_count * protocol["steps"] * 3
    result["numpy_strict_stage_state_checks"] = objective.scalar_trajectory_count * (protocol["steps"] * 4 + 1)
    result["teacher_torch_rhs_evaluations"] = teacher_flow.rhs_calls
    result["all_completed_stages_inside_domain"] = True
    checks = {"fixed_outer_iterations_completed": len(history) == spec["outer_iterations"],
              "initial_gradient_check": result["gradient_check"]["pass"]}
    for name, prefix in (("train", "training"), ("heldout", "heldout")):
        final = result["final"][name]
        final["mse_fraction_of_initial"] = final["normalized_mse"] / result["baseline"][name]["normalized_mse"]
        checks[name + "_relative_quality"] = bool(final["mse_fraction_of_initial"] <= protocol["quality_gates"][prefix + "_mse_ratio_max"])
        checks[name + "_absolute_quality"] = bool(final["normalized_rmse"] <= protocol["quality_gates"][prefix + "_normalized_rmse_max"])
    result["checks"] = checks
    result["pass"] = all(checks.values())
    result["status"] = "pass" if result["pass"] else ("budget_partial" if len(history) < 16 else "quality_fail")
    result["timings_seconds"]["payload_entry_to_completed_result"] = time.perf_counter() - started
    result["peak_process_resident_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    result["timing_scope"] = spec["timing_scope"]
    result["comparison_claims"] = {"optimal_time_to_quality": False, "statistical_speedup": False,
                                   "derivative_free_training": False, "natural_data_quality": False}
    return result


def main(argv=None, payload_started=None):
    parser = argparse.ArgumentParser()
    for name in ("lm-protocol", "protocol", "table", "output", "progress"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    args.payload_started = payload_started or ENTRY_TIME
    if args.output.exists() or args.progress.exists():
        raise FileExistsError("fresh output and progress required")
    with args.progress.open("x"):
        pass
    def checkpoint(event, content):
        with args.progress.open("a") as stream:
            stream.write(json.dumps({"event": event, "content": content}, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"event": event, "outer_iteration": content.get("outer_iteration"),
                          "train_mse": content.get("post_update_train_mse"),
                          "elapsed_seconds": content.get("elapsed_seconds")}), flush=True)
    try:
        result = run(args, checkpoint)
    except Exception as exc:
        result = {"schema": "hcsn-lm-identification-result-v1", "status": "execution_fail", "pass": False,
                  "error_type": type(exc).__name__, "error": str(exc), "traceback": traceback.format_exc(),
                  "lm_script_sha256": sha(__file__)}
    result["progress_file_sha256"] = sha(args.progress)
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
