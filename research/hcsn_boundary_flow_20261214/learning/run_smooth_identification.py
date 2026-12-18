"""One frozen four-state learning task, one same-core Adam/Box-GN pair.

Teacher generation, all derivative/candidate costs, and final diagnostics are
included. One timing pair is an execution-cost observation, not a stable
optimizer speed estimate. Any failure or incomplete budget is retained.
"""
import time
ENTRY_TIME = time.perf_counter()
import os
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import traceback

import numpy as np

from box_qp4 import fixed_self_check
from independent_box_qp4_bounds import fixed_random_checks
from smooth_learning_core import SharedSmoothFlow, normalized_from_theta, theta_from_normalized
from smooth_learning_optimizers import TrainingObjective, adam, box_gn, quality
from smooth_learning_preflight import verify

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metric(observed, target, protocol):
    difference = observed - target
    scales = np.asarray(protocol["channel_scales"] * len(protocol["graph"]))
    mse = float(np.mean((difference / scales)**2))
    return {"normalized_mse": mse, "normalized_rmse": float(np.sqrt(mse)),
            "physical_channel_rmse": [float(np.sqrt(np.mean(difference[..., index::4]**2))) for index in range(4)]}


def one_run(method, protocol, whole_start, checkpoint):
    started = time.perf_counter()
    model = SharedSmoothFlow(protocol)
    initial_parameters = normalized_from_theta(protocol["student_initial_theta"])
    parameters = initial_parameters.copy()
    lower, upper = np.asarray(protocol["parameter_lower"]), np.asarray(protocol["parameter_upper"])
    timings = {"configuration_and_parameter_preparation": time.perf_counter() - started}
    def record(event, content):
        checkpoint(event, {"method": method, **content})
    def expired():
        now = time.perf_counter()
        return (now - started > protocol["per_method_training_window_seconds"]
                or now - whole_start > protocol["whole_training_window_seconds"])
    stage = time.perf_counter()
    panel = protocol["panels"]["train"]
    target = model.evaluate(protocol["teacher_theta"], panel)["observed"]
    train_target_hash = hashlib.sha256(target.tobytes()).hexdigest()
    timings["fresh_fields_and_train_teacher_generation"] = time.perf_counter() - stage
    teacher_counts = model.counters()
    objective = TrainingObjective(model, panel, target, lower, upper)
    stage = time.perf_counter()
    current = objective.evaluate(parameters, "both")
    baseline = metric(current["observed"], target, protocol)
    difference = float(np.max(np.abs(current["forward_gradient"] - current["adjoint_gradient"])))
    tolerance = protocol["initial_gradient_check"]["forward_vs_adjoint_absolute_tolerance"]
    if difference > tolerance:
        raise ValueError("fresh-run initial forward/adjoint mismatch")
    gradient_check = {"forward": current["forward_gradient"].tolist(),
                      "adjoint": current["adjoint_gradient"].tolist(),
                      "max_absolute_difference": difference, "tolerance": tolerance, "pass": True}
    initial_singular = np.linalg.svd(current["jacobian"], compute_uv=False).tolist()
    timings["baseline_and_common_forward_adjoint_check"] = time.perf_counter() - stage
    record("before_training", {"baseline_train": baseline, "gradient_check": gradient_check,
                               "train_teacher_sha256": train_target_hash,
                               "initial_normalized_residual_jacobian_singular_values": initial_singular})
    stage = time.perf_counter()
    implementation, spec = ((adam, protocol["adjoint_adam"]) if method == "adjoint_adam"
                            else (box_gn, protocol["box_gn"]))
    parameters, current, history, first_gate = implementation(
        objective, parameters, current, spec, protocol["common_train_gate"], started, expired, record)
    timings["optimization_including_all_candidates_and_derivatives"] = time.perf_counter() - stage
    training_counts = model.counters()
    training_expired = expired()
    # A common final forward+reverse diagnostic is measured for both methods.
    # It is reported only; it cannot change the retained parameters or stop.
    stage = time.perf_counter()
    final_diagnostic = objective.evaluate(parameters, "both")
    final_train = metric(final_diagnostic["observed"], target, protocol)
    final_singular = np.linalg.svd(final_diagnostic["jacobian"], compute_uv=False).tolist()
    final_gradient_difference = float(np.max(np.abs(
        final_diagnostic["forward_gradient"] - final_diagnostic["adjoint_gradient"])))
    timings["final_training_sensitivity_diagnostic"] = time.perf_counter() - stage
    # No heldout labels or losses are evaluated before training ends.
    stage = time.perf_counter()
    heldout = protocol["panels"]["heldout"]
    heldout_target = model.evaluate(protocol["teacher_theta"], heldout)["observed"]
    heldout_target_hash = hashlib.sha256(heldout_target.tobytes()).hexdigest()
    heldout_initial = model.evaluate(theta_from_normalized(initial_parameters), heldout, heldout_target)
    heldout_final = model.evaluate(theta_from_normalized(parameters), heldout, heldout_target)
    baseline_heldout = metric(heldout_initial["observed"], heldout_target, protocol)
    final_heldout = metric(heldout_final["observed"], heldout_target, protocol)
    timings["heldout_teacher_initial_and_final_evaluation"] = time.perf_counter() - stage
    timings["fresh_start_to_heldout_validated_result"] = time.perf_counter() - started
    final_train["mse_fraction_of_initial"] = final_train["normalized_mse"] / baseline["normalized_mse"]
    final_heldout["mse_fraction_of_initial"] = final_heldout["normalized_mse"] / baseline_heldout["normalized_mse"]
    train_gate, heldout_gate = protocol["common_train_gate"], protocol["heldout_gate"]
    counts = model.counters()
    evaluations = objective.calls
    samples, steps = len(panel["physical_initial_state"]), protocol["steps"]
    expected_derivative = evaluations * samples * steps
    expected_primal = 4 * samples * steps
    checks = {"initial_forward_adjoint": gradient_check["pass"],
              "final_forward_adjoint": final_gradient_difference <= tolerance,
              "train_absolute": final_train["normalized_mse"] <= train_gate["normalized_mse_max"],
              "train_relative": final_train["mse_fraction_of_initial"] <= train_gate["fraction_of_initial_mse_max"],
              "heldout_absolute": final_heldout["normalized_mse"] <= heldout_gate["normalized_mse_max"],
              "heldout_relative": final_heldout["mse_fraction_of_initial"] <= heldout_gate["fraction_of_initial_mse_max"],
              "complete_derivative_counts": counts["actual_ssprk3_derivative_steps"] == expected_derivative,
              "complete_primal_counts": counts["actual_ssprk3_primal_steps"] == expected_primal,
              "within_complete_method_budget": timings["fresh_start_to_heldout_validated_result"] <= protocol["per_method_complete_budget_seconds"]}
    if quality(current["mse"], baseline["normalized_mse"], train_gate) != (first_gate is not None):
        raise ValueError("first-common-gate accounting mismatch")
    final_theta = theta_from_normalized(parameters)
    theta_error = final_theta - np.asarray(protocol["teacher_theta"])
    result = {"method": method, "task": protocol["task"], "teacher_theta": protocol["teacher_theta"],
              "student_initial_theta": protocol["student_initial_theta"],
              "student_final_theta": final_theta.tolist(),
              "parameter_absolute_errors": np.abs(theta_error).tolist(),
              "parameter_relative_errors": (theta_error / np.asarray(protocol["teacher_theta"])).tolist(),
              "baseline": {"train": baseline, "heldout": baseline_heldout},
              "final": {"train": final_train, "heldout": final_heldout},
              "initial_gradient_check": gradient_check,
              "final_gradient_check": {"forward": final_diagnostic["forward_gradient"].tolist(),
                                       "adjoint": final_diagnostic["adjoint_gradient"].tolist(),
                                       "max_absolute_difference": final_gradient_difference},
              "normalized_residual_jacobian_singular_values": {"initial": initial_singular, "final": final_singular},
              "first_train_gate": first_gate, "iterations_completed": len(history), "history": history,
              "teacher_observation_sha256": {"train": train_target_hash, "heldout": heldout_target_hash},
              "final_observation_sha256": {"train": hashlib.sha256(final_diagnostic["observed"].tobytes()).hexdigest(),
                                           "heldout": hashlib.sha256(heldout_final["observed"].tobytes()).hexdigest()},
              "timings_seconds": timings, "total_counts": counts,
              "cumulative_counts_after_train_teacher": teacher_counts,
              "cumulative_counts_after_training": training_counts,
              "objective_evaluations_including_common_final_diagnostic": evaluations,
              "training_time_window_expired": training_expired,
              "all_visited_ssprk3_states_inside_rectangle": True,
              "checks": checks, "pass": all(checks.values()),
              "status": "pass" if all(checks.values()) else ("budget_partial" if training_expired and first_gate is None else "quality_fail")}
    if method == "box_gn":
        result.update(accepted_updates=sum(row["accepted_update"] for row in history),
                      qp_attempts=sum(len(row["trials"]) for row in history),
                      candidate_evaluations=sum(trial["candidate_evaluated_with_derivatives"]
                                                for row in history for trial in row["trials"]),
                      rejected_evaluated_candidates=sum(trial["candidate_evaluated_with_derivatives"] and not trial["accepted"]
                                                        for row in history for trial in row["trials"]))
    record("completed_method_run", {key: value for key, value in result.items() if key != "history"})
    return result


def run(args, checkpoint):
    started = min(ENTRY_TIME, getattr(args, "payload_started", ENTRY_TIME))
    protocol = json.loads(args.protocol.read_text())
    manifest = json.loads(args.manifest.read_text())
    for name, digest in manifest["files_sha256"].items():
        if sha(HERE.parent / name) != digest:
            raise ValueError("frozen source mismatch: " + name)
    if (not protocol["frozen_before_learning_execution"] or protocol["steps"] != 32
            or protocol["observed_steps"] != [4, 8, 16, 32]
            or protocol["method_order"] != ["adjoint_adam", "box_gn"]):
        raise ValueError("frozen small-task identity mismatch")
    setup_seconds = time.perf_counter() - started
    qp_started = time.perf_counter()
    qp_check = fixed_self_check()
    qp_check["independent_exact_rational_random_checks"] = fixed_random_checks()
    qp_seconds = time.perf_counter() - qp_started
    preflight = verify(protocol)
    checkpoint("preflight", {"protocol_sha256": sha(args.protocol), "qp": qp_check, "derivatives": preflight})
    runs = []
    if qp_check["pass"] and preflight["pass"]:
        for method in protocol["method_order"]:
            if time.perf_counter() - started > protocol["whole_training_window_seconds"]:
                break
            runs.append(one_run(method, protocol, started, checkpoint))
    complete = len(runs) == 2
    summary = {"learning_tasks": 1, "timing_pairs": 1 if complete else 0,
               "common_train_and_heldout_quality": complete and all(row["pass"] for row in runs)}
    if complete:
        left, right = runs
        summary.update(identical_teacher_hashes=left["teacher_observation_sha256"] == right["teacher_observation_sha256"],
                       identical_baselines=left["baseline"] == right["baseline"])
        qualified = (summary["common_train_and_heldout_quality"] and summary["identical_teacher_hashes"]
                     and summary["identical_baselines"])
        summary["qualified_single_cost_comparison"] = qualified
        if qualified:
            summary["single_execution_adam_over_box_complete_cost_ratio"] = (
                left["timings_seconds"]["fresh_start_to_heldout_validated_result"] /
                right["timings_seconds"]["fresh_start_to_heldout_validated_result"])
    elapsed = time.perf_counter() - started
    checks = {"four_dimensional_qp_check": qp_check["pass"], "actual_program_gradient_preflight": preflight["pass"],
              "both_planned_methods_completed": complete,
              "both_common_train_and_heldout_quality": summary["common_train_and_heldout_quality"],
              "same_teacher_hashes_and_baselines": bool(summary.get("identical_teacher_hashes") and summary.get("identical_baselines")),
              "within_whole_payload_budget": elapsed <= protocol["whole_payload_budget_seconds"]}
    return {"schema": "hcsn-smooth-four-state-identification-result-v1", "checks": checks,
            "pass": all(checks.values()), "status": "pass" if all(checks.values()) else ("budget_partial" if not complete else "quality_fail"),
            "source_sha256": {"protocol": sha(args.protocol), "manifest": sha(args.manifest), **manifest["files_sha256"]},
            "runtime": {"python": platform.python_version(), "numpy": np.__version__, "device": "cpu", "dtype": "float64",
                        "thread_environment": {name: os.environ[name] for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}},
            "shared_costs_seconds": {"payload_import_and_frozen_source_setup": setup_seconds,
                                      "four_dimensional_qp_check": qp_seconds, "complete_gradient_preflight": preflight["seconds"]},
            "qp_check": qp_check, "preflight": preflight, "runs": runs, "summary": summary,
            "payload_entry_to_completed_result_seconds": elapsed,
            "peak_process_resident_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "cost_scope": protocol["timing_contract"], "claim_policy": protocol["claim_policy"],
            "internal_stages_provided_to_training_target": False, "natural_data_training": False,
            "foundation_model_claim": False, "parameter_recovery_required_by_quality_gate": False}


def main(argv=None, payload_started=None):
    parser = argparse.ArgumentParser()
    for name in ("protocol", "manifest", "output", "progress"):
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
        print(json.dumps({"event": event, **{key: content.get(key) for key in
                         ("method", "iteration", "post_update_train_mse", "status")}}, allow_nan=False), flush=True)
    try:
        result = run(args, checkpoint)
    except Exception as exc:
        result = {"schema": "hcsn-smooth-four-state-identification-result-v1", "status": "execution_fail", "pass": False,
                  "error_type": type(exc).__name__, "error": str(exc), "traceback": traceback.format_exc(),
                  "runner_sha256": sha(__file__)}
    result["progress_file_sha256"] = sha(args.progress)
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result.get(key) for key in ("schema", "status", "pass", "summary", "checks", "payload_entry_to_completed_result_seconds")}, allow_nan=False), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
