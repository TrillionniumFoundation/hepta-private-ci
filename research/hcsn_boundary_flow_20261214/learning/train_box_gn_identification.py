"""Failure-informed, physical-coordinate box Gauss--Newton experiment.

Preserves the failed sigmoid-coordinate LM record. Student derivatives are
analytic forward sensitivities; Torch generates only the common no-grad teacher.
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
from box_qp import solve_box_qp, fixed_self_check
from independent_review import IndependentField
from replay_system_identification import panel_observations, metrics
from train_lm_identification import initial_gradient_check
from train_system_identification import observations as torch_observations
from torch_crosscheck import TorchFlow, torch

HERE = Path(__file__).resolve().parent
CHAIN = np.array([.5, .9, .00049])
OFFSET = np.array([0., .3, 0.])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def physical(parameters):
    return OFFSET + CHAIN * parameters


class Objective:
    def __init__(self, field, protocol, targets, lower, upper):
        self.field, self.protocol, self.targets = field, protocol, targets
        self.lower, self.upper = lower, upper
        self.calls, self.scalar_trajectory_count = 0, 0

    def evaluate(self, parameters, name, panel=None):
        if not np.isfinite(parameters).all() or np.any(parameters < self.lower) or np.any(parameters > self.upper):
            raise ValueError("normalized physical parameter box")
        panel = panel or self.protocol["panels"][name]
        observed, sensitivity = panel_observations(self.field, panel, physical(parameters), self.protocol)
        self.calls += 1
        self.scalar_trajectory_count += len(panel["physical_initial_state"])
        scales = np.asarray(self.protocol["channel_scales"] * self.field.graph.shape[0])
        residual = ((observed - self.targets[name]) / scales).ravel() / np.sqrt(observed.size)
        derivative = (sensitivity / scales[:, None]).reshape(-1, 4) / np.sqrt(observed.size)
        jacobian = derivative[:, :3] * CHAIN
        if not np.isfinite(residual).all() or not np.isfinite(jacobian).all():
            raise ValueError("nonfinite residual or forward derivative")
        return {"mse": float(residual @ residual), "residual": residual, "jacobian": jacobian,
                "initial_a_gradient": float(2 * residual @ derivative[:, 3]),
                "metrics": metrics(observed, self.targets[name], self.protocol)}


def optimize(objective, parameters, current, spec, started, checkpoint):
    damping, radius = spec["initial_damping"], spec["initial_radius"]
    history = []
    for iteration in range(spec["outer_iterations"]):
        if time.perf_counter() - started > spec["time_budget_seconds"]:
            break
        round_start, calls_before = time.perf_counter(), objective.calls
        residual, jacobian = current["residual"], current["jacobian"]
        normal, gradient = jacobian.T @ jacobian, jacobian.T @ residual
        diagonal = np.maximum(np.diag(normal), spec["normal_diagonal_floor"])
        loss = current["mse"]
        projected = parameters - np.clip(parameters - gradient, objective.lower, objective.upper)
        projected_norm = float(np.max(np.abs(projected)))
        accepted, no_op, trials = False, False, []
        damping_start, radius_start = damping, radius
        if projected_norm <= spec["projected_half_gradient_noop_tolerance"]:
            no_op = True
        else:
            for attempt in range(spec["maximum_attempts_per_iteration"]):
                if time.perf_counter() - started > spec["time_budget_seconds"]:
                    break
                trial_start = time.perf_counter()
                lower = np.maximum(objective.lower - parameters, -radius)
                upper = np.minimum(objective.upper - parameters, radius)
                if np.any(lower > 0) or np.any(upper < 0):
                    raise ValueError("zero must remain a feasible trust step")
                direction, qp = solve_box_qp(normal + damping * np.diag(diagonal), gradient,
                                             lower, upper, spec["qp_feasibility_tolerance"],
                                             spec["qp_projected_kkt_tolerance"])
                # Addition can round outside a closed endpoint by an ulp.
                # Recompute the actual feasible direction before prediction.
                candidate_parameters = np.clip(parameters + direction, objective.lower, objective.upper)
                direction = candidate_parameters - parameters
                prediction = float(-2 * gradient @ direction - direction @ normal @ direction)
                record = {"attempt": attempt + 1, "damping": damping, "radius": radius,
                          "normalized_step": direction.tolist(), "theta": physical(candidate_parameters).tolist(),
                          "predicted_mse_decrease": prediction, "qp": qp,
                          "candidate_evaluated_with_derivatives": False, "accepted": False}
                ratio = None
                if np.isfinite(prediction) and prediction > 0:
                    candidate = objective.evaluate(candidate_parameters, "train")
                    actual = loss - candidate["mse"]
                    ratio = actual / prediction
                    accepted = bool(np.isfinite(ratio) and ratio >= spec["acceptance_ratio_min"])
                    record.update(candidate_evaluated_with_derivatives=True,
                                  train_mse=candidate["mse"], actual_mse_decrease=actual,
                                  actual_over_predicted=ratio, accepted=accepted)
                old_radius = radius
                if ratio is None or ratio < spec["poor_ratio"]:
                    radius = max(spec["minimum_radius"], radius * spec["poor_radius_factor"])
                    damping = min(spec["maximum_damping"], damping * spec["poor_damping_factor"])
                elif ratio > spec["good_ratio"]:
                    damping = max(spec["minimum_damping"], damping * spec["good_damping_factor"])
                    if np.max(np.abs(direction)) >= spec["trust_boundary_fraction"] * old_radius:
                        radius = min(spec["maximum_radius"], old_radius * spec["good_boundary_radius_factor"])
                record.update(radius_after=radius, damping_after=damping,
                              seconds_including_qp_and_derivatives=time.perf_counter() - trial_start)
                trials.append(record)
                if accepted:
                    parameters, current = candidate_parameters, candidate
                    break
        record = {"outer_iteration": iteration + 1, "pre_update_train_mse": loss,
                  "post_update_train_mse": current["mse"], "post_update_theta": physical(parameters).tolist(),
                  "post_update_normalized_parameters": parameters.tolist(),
                  "projected_half_gradient_infinity": projected_norm,
                  "damping_before": damping_start, "damping_after": damping,
                  "radius_before": radius_start, "radius_after": radius,
                  "accepted_update": accepted, "stationary_noop": no_op,
                  "retained_original_parameters": not accepted, "trials": trials,
                  "candidate_evaluations_including_derivatives": objective.calls - calls_before,
                  "iteration_seconds": time.perf_counter() - round_start,
                  "elapsed_seconds": time.perf_counter() - started}
        history.append(record)
        checkpoint("box_gn_iteration", record)
    return parameters, current, history


def run(args, checkpoint):
    started = min(ENTRY_TIME, getattr(args, "payload_started", ENTRY_TIME))
    spec, protocol = [json.loads(path.read_text()) for path in (args.box_protocol, args.protocol)]
    assert spec["frozen_before_box_gn_execution"] and spec["outer_iterations"] == 16
    for name, digest in spec["source_sha256"].items():
        assert sha(HERE / name) == digest
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    teacher_flow = TorchFlow(args.table, protocol["graph"], "cpu")
    parameters = (np.asarray(protocol["student_initial_theta"]) - OFFSET) / CHAIN
    lower, upper = np.asarray(spec["parameter_lower"]), np.asarray(spec["parameter_upper"])
    result = {"schema": "hcsn-box-gn-identification-result-v1", "uses_backpropagation": False,
              "uses_forward_derivatives": True, "trainable_shared_parameters": 3,
              "designed_after_lm_quality_failure": True, "prior_failed_result_sha256": spec["prior_failed_result_sha256"],
              "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                          "torch": torch.__version__, "device": "cpu", "dtype": "float64",
                          "torch_threads": torch.get_num_threads(),
                          "thread_environment": {key: os.environ[key] for key in
                              ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}},
              "source_sha256": {"box_gn_script": sha(__file__), "box_qp": sha(HERE / "box_qp.py"),
                                 "gradient_check_helper": sha(HERE / "train_lm_identification.py"),
                                 "box_protocol": sha(args.box_protocol), "base_protocol": sha(args.protocol),
                                 "table": sha(args.table)},
              "teacher_theta": protocol["teacher_theta"], "student_initial_theta": physical(parameters).tolist(),
              "timings_seconds": {}, "scope": spec["scope"], "comparison_policy": spec["comparison_policy"]}
    result["qp_fixed_self_checks"] = fixed_self_check()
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
    objective = Objective(IndependentField(args.table, protocol["graph"], 4.), protocol, targets, lower, upper)
    stage = time.perf_counter()
    current = objective.evaluate(parameters, "train")
    heldout = objective.evaluate(parameters, "heldout")
    result["baseline"] = {"train": current["metrics"], "heldout": heldout["metrics"]}
    result["gradient_check"] = initial_gradient_check(objective, parameters, current, protocol)
    for row in result["gradient_check"]["records"]:
        row["coordinate"] = row["coordinate"].replace("raw_parameter", "normalized_physical_parameter")
    result["timings_seconds"]["baseline_and_gradient_checks"] = time.perf_counter() - stage
    checkpoint("before_training", {"baseline": result["baseline"], "gradient_check": result["gradient_check"]})
    assert result["gradient_check"]["pass"]
    stage = time.perf_counter()
    parameters, current, history = optimize(objective, parameters, current, spec, started, checkpoint)
    result["timings_seconds"]["optimizer_including_qp_and_all_candidates"] = time.perf_counter() - stage
    result["history"] = history
    stage = time.perf_counter()
    result["final"] = {name: objective.evaluate(parameters, name)["metrics"] for name in protocol["panels"]}
    result["timings_seconds"]["final_training_and_heldout_evaluation"] = time.perf_counter() - stage
    result["student_final_theta"] = physical(parameters).tolist()
    result["parameter_absolute_errors"] = np.abs(physical(parameters) - protocol["teacher_theta"]).tolist()
    result["outer_iterations_completed"] = len(history)
    result["accepted_updates"] = sum(row["accepted_update"] for row in history)
    result["qp_attempts"] = sum(len(row["trials"]) for row in history)
    result["candidate_evaluations"] = sum(trial["candidate_evaluated_with_derivatives"] for row in history for trial in row["trials"])
    result["rejected_evaluated_candidates"] = sum(trial["candidate_evaluated_with_derivatives"] and not trial["accepted"]
                                                 for row in history for trial in row["trials"])
    result["total_numpy_objective_and_derivative_evaluations"] = objective.calls
    result["numpy_single_trajectory_evaluations"] = objective.scalar_trajectory_count
    result["numpy_rhs_evaluations_with_derivatives"] = objective.scalar_trajectory_count * protocol["steps"] * 3
    result["numpy_strict_stage_state_checks"] = objective.scalar_trajectory_count * (protocol["steps"] * 4 + 1)
    result["teacher_torch_rhs_evaluations"] = teacher_flow.rhs_calls
    result["all_completed_stages_inside_domain"] = True
    checks = {"fixed_outer_iterations_completed": len(history) == spec["outer_iterations"],
              "initial_gradient_check": result["gradient_check"]["pass"],
              "qp_fixed_self_checks": result["qp_fixed_self_checks"]["pass"]}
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
    result["timing_scope"] = spec["cost_policy"]
    result["comparison_claims"] = {"optimal_time_to_quality": False, "statistical_speedup": False,
                                   "derivative_free_training": False, "natural_data_quality": False}
    return result


def main(argv=None, payload_started=None):
    parser = argparse.ArgumentParser()
    for name in ("box-protocol", "protocol", "table", "output", "progress"):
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
        result = {"schema": "hcsn-box-gn-identification-result-v1", "status": "execution_fail", "pass": False,
                  "error_type": type(exc).__name__, "error": str(exc), "traceback": traceback.format_exc(),
                  "box_gn_script_sha256": sha(__file__)}
    result["progress_file_sha256"] = sha(args.progress)
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
