"""Failure-informed, fixed-128-update BP qualification of the four-state flow.

The earlier six-update heldout failure remains immutable. This new protocol
keeps its teacher/train input and Adam schedule, selects only update128, and
evaluates a new twelve-trajectory heldout panel after training has ended.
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

from run_smooth_identification import metric, sha
from smooth_learning_core import SharedSmoothFlow, normalized_from_theta, theta_from_normalized
from smooth_learning_optimizers import TrainingObjective, quality
from smooth_learning_preflight import verify

HERE = Path(__file__).resolve().parent


def run(args, checkpoint):
    payload_started = min(ENTRY_TIME, getattr(args, "payload_started", ENTRY_TIME))
    protocol, manifest = [json.loads(path.read_text()) for path in (args.protocol, args.manifest)]
    for name, expected in manifest["files_sha256"].items():
        if sha(HERE.parent / name) != expected:
            raise ValueError("frozen repair source mismatch: " + name)
    if (not protocol["frozen_before_repair_learning_execution"] or protocol["selected_update"] != 128
            or protocol["steps"] != 32 or protocol["observed_steps"] != [4, 8, 16, 32]
            or protocol["adjoint_adam"]["maximum_updates"] != 128):
        raise ValueError("fixed repair protocol identity")
    setup_seconds = time.perf_counter() - payload_started
    preflight = verify(protocol)
    checkpoint("preflight", preflight)
    if not preflight["pass"]:
        raise ValueError("actual-N6 gradient preflight failed")
    started = time.perf_counter()
    model = SharedSmoothFlow(protocol)
    panel = protocol["panels"]["train"]
    initial_u = normalized_from_theta(protocol["student_initial_theta"])
    parameters = initial_u.copy()
    lower, upper = np.asarray(protocol["parameter_lower"]), np.asarray(protocol["parameter_upper"])
    timings = {"configuration_and_parameter_preparation": time.perf_counter() - started}
    stage = time.perf_counter()
    target = model.evaluate(protocol["teacher_theta"], panel)["observed"]
    train_teacher_sha = hashlib.sha256(target.tobytes()).hexdigest()
    if train_teacher_sha != protocol["unchanged_train_teacher_sha256"]:
        raise ValueError("repair no longer uses the original train teacher observations")
    timings["fresh_fields_and_train_teacher_generation"] = time.perf_counter() - stage
    objective = TrainingObjective(model, panel, target, lower, upper)
    stage = time.perf_counter()
    current = objective.evaluate(parameters, "both")
    baseline = metric(current["observed"], target, protocol)
    initial_gradient_difference = float(np.max(np.abs(current["forward_gradient"] - current["adjoint_gradient"])))
    tolerance = protocol["initial_gradient_check"]["forward_vs_adjoint_absolute_tolerance"]
    if initial_gradient_difference > tolerance:
        raise ValueError("repair initial forward/adjoint mismatch")
    initial_gradient = {"forward": current["forward_gradient"].tolist(), "adjoint": current["adjoint_gradient"].tolist(),
                        "max_absolute_difference": initial_gradient_difference}
    initial_singular = np.linalg.svd(current["jacobian"], compute_uv=False).tolist()
    timings["baseline_and_common_gradient_diagnostic"] = time.perf_counter() - stage
    checkpoint("before_fixed_training", {"baseline_train": baseline, "train_teacher_sha256": train_teacher_sha,
                                          "initial_gradient": initial_gradient})
    stage = time.perf_counter()
    spec = protocol["adjoint_adam"]
    beta1, beta2 = spec["betas"]
    moment, variance = np.zeros(4), np.zeros(4)
    history, first_train_gate = [], None
    training_expired = False
    for iteration in range(1, spec["maximum_updates"] + 1):
        if (time.perf_counter() - started > protocol["training_window_seconds"]
                or time.perf_counter() - payload_started > protocol["whole_training_window_seconds"]):
            training_expired = True
            break
        round_started = time.perf_counter()
        gradient = current["adjoint_gradient"]
        moment = beta1 * moment + (1 - beta1) * gradient
        variance = beta2 * variance + (1 - beta2) * gradient**2
        if not np.isfinite(moment).all() or not np.isfinite(variance).all():
            raise ValueError("nonfinite fixed Adam moments")
        rate = spec["learning_rate"] if iteration <= 80 else spec["learning_rate_after_update80"]
        raw_direction = -rate * (moment / (1 - beta1**iteration)) / (
            np.sqrt(variance / (1 - beta2**iteration)) + spec["epsilon"])
        candidate = np.clip(parameters + raw_direction, lower, upper)
        next_result = objective.evaluate(candidate, "adjoint")
        met_gate = quality(next_result["mse"], baseline["normalized_mse"], protocol["common_train_gate"])
        elapsed = time.perf_counter() - started
        if met_gate and first_train_gate is None:
            first_train_gate = {"iteration": iteration, "seconds": elapsed,
                                "used_for_stopping_or_model_selection": False}
        record = {"iteration": iteration, "pre_update_train_mse": current["mse"],
                  "post_update_train_mse": next_result["mse"], "learning_rate": rate,
                  "adjoint_gradient": gradient.tolist(), "first_moment": moment.tolist(),
                  "second_moment": variance.tolist(), "normalized_step": (candidate - parameters).tolist(),
                  "post_update_normalized_parameters": candidate.tolist(),
                  "post_update_theta": theta_from_normalized(candidate).tolist(),
                  "projection_active": bool(np.any(candidate != parameters + raw_direction)),
                  "train_gate_met_at_this_update": met_gate,
                  "candidate_evaluations_with_adjoint": 1,
                  "iteration_seconds": time.perf_counter() - round_started, "elapsed_seconds": elapsed}
        parameters, current = candidate, next_result
        history.append(record)
        checkpoint("fixed_adam_iteration", record)
    timings["all_fixed_updates_including_reverse_derivatives"] = time.perf_counter() - stage
    training_counts = model.counters()
    stage = time.perf_counter()
    final_diagnostic = objective.evaluate(parameters, "both")
    final_train = metric(final_diagnostic["observed"], target, protocol)
    final_singular = np.linalg.svd(final_diagnostic["jacobian"], compute_uv=False).tolist()
    final_gradient_difference = float(np.max(np.abs(final_diagnostic["forward_gradient"] - final_diagnostic["adjoint_gradient"])))
    timings["final_train_forward_reverse_sensitivity_diagnostic"] = time.perf_counter() - stage
    # All new heldout target and loss computation begins strictly here.
    stage = time.perf_counter()
    heldout = protocol["panels"]["heldout"]
    heldout_target = model.evaluate(protocol["teacher_theta"], heldout)["observed"]
    heldout_teacher_sha = hashlib.sha256(heldout_target.tobytes()).hexdigest()
    initial_heldout = model.evaluate(theta_from_normalized(initial_u), heldout, heldout_target)
    final_heldout_result = model.evaluate(theta_from_normalized(parameters), heldout, heldout_target)
    baseline_heldout = metric(initial_heldout["observed"], heldout_target, protocol)
    final_heldout = metric(final_heldout_result["observed"], heldout_target, protocol)
    heldout_groups = []
    for index, seed in enumerate(heldout["seeds"]):
        part = slice(4 * index, 4 * index + 4)
        heldout_groups.append({"seed": seed,
                               "initial": metric(initial_heldout["observed"][:, part], heldout_target[:, part], protocol),
                               "final": metric(final_heldout_result["observed"][:, part], heldout_target[:, part], protocol),
                               "used_for_selection_or_additional_gate": False})
    timings["new_heldout_teacher_initial_final_and_group_diagnostics"] = time.perf_counter() - stage
    timings["fresh_method_start_to_new_heldout_validated_result"] = time.perf_counter() - started
    final_train["mse_fraction_of_initial"] = final_train["normalized_mse"] / baseline["normalized_mse"]
    final_heldout["mse_fraction_of_initial"] = final_heldout["normalized_mse"] / baseline_heldout["normalized_mse"]
    counts = model.counters()
    derivative_steps = (len(history) + 2) * 4 * protocol["steps"]
    primal_steps = (4 + 3 * 12) * protocol["steps"]
    theta = theta_from_normalized(parameters)
    teacher_theta = np.asarray(protocol["teacher_theta"])
    gate = protocol["common_train_gate"]
    heldout_gate = protocol["heldout_gate"]
    checks = {"actual_program_gradient_preflight": preflight["pass"],
              "all_128_fixed_updates_completed": len(history) == protocol["selected_update"],
              "only_final_update_selected": len(history) == 128,
              "initial_forward_adjoint": initial_gradient_difference <= tolerance,
              "final_forward_adjoint": final_gradient_difference <= tolerance,
              "train_absolute": final_train["normalized_mse"] <= gate["normalized_mse_max"],
              "train_relative": final_train["mse_fraction_of_initial"] <= gate["fraction_of_initial_mse_max"],
              "new_heldout_absolute": final_heldout["normalized_mse"] <= heldout_gate["normalized_mse_max"],
              "new_heldout_relative": final_heldout["mse_fraction_of_initial"] <= heldout_gate["fraction_of_initial_mse_max"],
              "unchanged_train_teacher_byte_identity": train_teacher_sha == protocol["unchanged_train_teacher_sha256"],
              "derivative_step_accounting": counts["actual_ssprk3_derivative_steps"] == derivative_steps,
              "primal_step_accounting": counts["actual_ssprk3_primal_steps"] == primal_steps,
              "method_complete_budget": timings["fresh_method_start_to_new_heldout_validated_result"] <= protocol["complete_method_budget_seconds"],
              "whole_payload_budget": time.perf_counter() - payload_started <= protocol["whole_payload_budget_seconds"]}
    return {"schema": "hcsn-smooth-adam-fixed-budget-repair-result-v1", "status": "pass" if all(checks.values()) else
            ("budget_partial" if training_expired else "quality_fail"), "pass": all(checks.values()), "checks": checks,
            "protocol_sha256": sha(args.protocol), "manifest_sha256": sha(args.manifest),
            "source_sha256": manifest["files_sha256"], "prior_failed_result_sha256": protocol["prior_failed_result_sha256"],
            "teacher_theta": protocol["teacher_theta"], "student_initial_theta": protocol["student_initial_theta"],
            "student_final_theta": theta.tolist(), "parameter_absolute_errors": np.abs(theta - teacher_theta).tolist(),
            "parameter_relative_errors": ((theta - teacher_theta) / teacher_theta).tolist(),
            "receiver_alpha": {"teacher": float(teacher_theta[1] * teacher_theta[3]), "student": float(theta[1] * theta[3])},
            "baseline": {"train": baseline, "new_heldout": baseline_heldout},
            "final": {"train": final_train, "new_heldout": final_heldout}, "new_heldout_group_diagnostics": heldout_groups,
            "teacher_observation_sha256": {"train": train_teacher_sha, "new_heldout": heldout_teacher_sha},
            "initial_gradient": initial_gradient,
            "final_gradient": {"forward": final_diagnostic["forward_gradient"].tolist(),
                               "adjoint": final_diagnostic["adjoint_gradient"].tolist(),
                               "max_absolute_difference": final_gradient_difference},
            "normalized_residual_jacobian_singular_values": {"initial": initial_singular, "final": final_singular},
            "first_train_gate_diagnostic_only": first_train_gate,
            "iterations_completed": len(history), "selected_update": len(history), "history": history,
            "training_window_expired": training_expired, "total_counts": counts,
            "cumulative_counts_after_training": training_counts, "timings_seconds": timings,
            "shared_costs_seconds": {"payload_import_and_source_setup": setup_seconds, "full_gradient_preflight": preflight["seconds"]},
            "preflight": preflight, "payload_entry_to_completed_result_seconds": time.perf_counter() - payload_started,
            "peak_process_resident_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "runtime": {"python": platform.python_version(), "numpy": np.__version__, "device": "cpu", "dtype": "float64",
                        "thread_environment": {name: os.environ[name] for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}},
            "claim_policy": protocol["claim_policy"], "cost_scope": protocol["timing_contract"],
            "original_failure_replaced": False, "same_quality_optimizer_speed_comparison_performed": False,
            "natural_data_training": False, "foundation_model_claim": False}


def main(argv=None, payload_started=None):
    parser = argparse.ArgumentParser()
    for name in ("protocol", "manifest", "output", "progress"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    args.payload_started = payload_started or ENTRY_TIME
    if args.output.exists() or args.progress.exists():
        raise FileExistsError("fresh repair output paths required")
    with args.progress.open("x"):
        pass
    def checkpoint(event, content):
        with args.progress.open("a") as stream:
            stream.write(json.dumps({"event": event, "content": content}, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"event": event, **{key: content.get(key) for key in
                                           ("iteration", "post_update_train_mse")}}, allow_nan=False), flush=True)
    try:
        result = run(args, checkpoint)
    except Exception as error:
        result = {"schema": "hcsn-smooth-adam-fixed-budget-repair-result-v1", "status": "execution_fail", "pass": False,
                  "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
                  "runner_sha256": sha(__file__)}
    result["progress_file_sha256"] = sha(args.progress)
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result.get(key) for key in ("status", "pass", "checks", "final", "iterations_completed",
                                                    "payload_entry_to_completed_result_seconds")}, allow_nan=False), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
