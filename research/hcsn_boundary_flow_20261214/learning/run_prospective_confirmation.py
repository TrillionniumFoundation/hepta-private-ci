"""One frozen two-case, three-pair same-core prospective CPU comparison.

Every method run regenerates targets and measures the full specified window.
Heldout data are untouched until its training run has already stopped. A
failed method never contributes a putative speedup ratio.
"""
import time
ENTRY_TIME = time.perf_counter()
import os
for _variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                  "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_variable] = "1"
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import traceback

import numpy as np

from box_qp import fixed_self_check
from confirmation_optimizers import TrainingObjective, adam, box_gn, quality
from confirmation_preflight import verify
from shared_identification_core import SharedFlow, normalized_from_theta, theta_from_normalized

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metric(observed, target, protocol):
    difference = observed - target
    scales = np.asarray(protocol["channel_scales"] * len(protocol["graph"]))
    mse = float(np.mean((difference / scales)**2))
    return {"normalized_mse": mse, "normalized_rmse": float(np.sqrt(mse)),
            "physical_channel_rmse": [float(np.sqrt(np.mean(difference[..., channel::3]**2))) for channel in range(3)]}


def counter(model):
    return {"rhs_with_local_derivatives": model.rhs_calls,
            "strict_stage_state_checks": model.state_checks,
            "panel_evaluations": model.panel_evaluations}


def one_run(method, case, replicate, protocol, box_spec, table, whole_start, checkpoint):
    started = time.perf_counter()
    model = SharedFlow(table, protocol)
    initial_parameters = normalized_from_theta(protocol["student_initial_theta"])
    parameters = initial_parameters.copy()
    lower, upper = np.asarray(protocol["parameter_lower"]), np.asarray(protocol["parameter_upper"])
    timings = {"fresh_field_and_parameter_preparation": time.perf_counter() - started}
    identity = {"case": case["name"], "replicate": replicate, "method": method}
    def record(event, content):
        checkpoint(event, {**identity, **content})
    def expired():
        now = time.perf_counter()
        return (now - started > protocol["per_run_budget_seconds"]
                or now - whole_start > protocol["whole_payload_budget_seconds"])
    stage = time.perf_counter()
    target = model.evaluate(case["teacher_theta"], case["panels"]["train"])["observed"]
    train_target_hash = hashlib.sha256(target.tobytes()).hexdigest()
    timings["train_teacher_generation"] = time.perf_counter() - stage
    teacher_train_counters = counter(model)
    objective = TrainingObjective(model, case["panels"]["train"], target, lower, upper)
    stage = time.perf_counter()
    current = objective.evaluate(parameters, "both")
    baseline = metric(current["observed"], target, protocol)
    gradient_difference = float(np.max(np.abs(current["forward_gradient"] - current["adjoint_gradient"])))
    tolerance = protocol["initial_gradient_check"]["forward_vs_adjoint_absolute_tolerance"]
    if gradient_difference > tolerance:
        raise ValueError("fresh-case initial forward/adjoint mismatch")
    gradient_check = {"forward": current["forward_gradient"].tolist(), "adjoint": current["adjoint_gradient"].tolist(),
                      "max_absolute_difference": gradient_difference, "tolerance": tolerance, "pass": True}
    timings["baseline_and_common_gradient_check"] = time.perf_counter() - stage
    record("before_training", {"baseline_train": baseline, "gradient_check": gradient_check,
                               "train_teacher_sha256": train_target_hash})
    stage = time.perf_counter()
    implementation, optimizer_spec = ((adam, protocol["adjoint_adam"]) if method == "adjoint_adam"
                                      else (box_gn, box_spec))
    parameters, current, history, first_gate = implementation(
        objective, parameters, current, optimizer_spec, protocol["common_train_gate"], started, expired, record)
    timings["optimization_including_all_candidates_and_derivatives"] = time.perf_counter() - stage
    training_counters = counter(model)
    final_train = metric(current["observed"], target, protocol)
    # Nothing involving heldout targets or losses occurs before this point.
    stage = time.perf_counter()
    heldout = case["panels"]["heldout"]
    heldout_target = model.evaluate(case["teacher_theta"], heldout)["observed"]
    heldout_target_hash = hashlib.sha256(heldout_target.tobytes()).hexdigest()
    baseline_heldout = model.evaluate(theta_from_normalized(initial_parameters), heldout, heldout_target)
    final_heldout = model.evaluate(theta_from_normalized(parameters), heldout, heldout_target)
    baseline_heldout_metric = metric(baseline_heldout["observed"], heldout_target, protocol)
    final_heldout_metric = metric(final_heldout["observed"], heldout_target, protocol)
    timings["heldout_teacher_initial_and_final_evaluation"] = time.perf_counter() - stage
    timings["fresh_start_to_heldout_validated_result"] = time.perf_counter() - started
    final_train["mse_fraction_of_initial"] = final_train["normalized_mse"] / baseline["normalized_mse"]
    final_heldout_metric["mse_fraction_of_initial"] = final_heldout_metric["normalized_mse"] / baseline_heldout_metric["normalized_mse"]
    train_gate, heldout_gate = protocol["common_train_gate"], protocol["heldout_gate"]
    checks = {"common_initial_gradient": gradient_check["pass"],
              "train_absolute": final_train["normalized_mse"] <= train_gate["normalized_mse_max"],
              "train_relative": final_train["mse_fraction_of_initial"] <= train_gate["fraction_of_initial_mse_max"],
              "heldout_absolute": final_heldout_metric["normalized_mse"] <= heldout_gate["normalized_mse_max"],
              "heldout_relative": final_heldout_metric["mse_fraction_of_initial"] <= heldout_gate["fraction_of_initial_mse_max"]}
    assert quality(current["mse"], baseline["normalized_mse"], train_gate) == (first_gate is not None)
    counts = counter(model)
    assert counts["rhs_with_local_derivatives"] == counts["panel_evaluations"] * 12 * protocol["steps"] * 3
    assert counts["strict_stage_state_checks"] == counts["panel_evaluations"] * 12 * (protocol["steps"] * 6 + 1)
    result = {**identity, "teacher_theta": case["teacher_theta"],
              "student_initial_theta": protocol["student_initial_theta"],
              "student_final_theta": theta_from_normalized(parameters).tolist(),
              "parameter_absolute_errors": np.abs(theta_from_normalized(parameters) - case["teacher_theta"]).tolist(),
              "baseline": {"train": baseline, "heldout": baseline_heldout_metric},
              "final": {"train": final_train, "heldout": final_heldout_metric},
              "initial_gradient_check": gradient_check, "first_train_gate": first_gate,
              "iterations_completed": len(history), "history": history,
              "teacher_observation_sha256": {"train": train_target_hash, "heldout": heldout_target_hash},
              "timings_seconds": timings, "total_counts": counts,
              "cumulative_counts_after_train_teacher": teacher_train_counters,
              "cumulative_counts_after_training": training_counters,
              "training_objective_evaluations": objective.calls,
              "all_visited_ssprk3_states_inside_rectangle": True,
              "checks": checks, "pass": all(checks.values()),
              "status": "pass" if all(checks.values()) else ("budget_partial" if expired() and first_gate is None else "quality_fail")}
    if method == "box_gn":
        result.update(accepted_updates=sum(row["accepted_update"] for row in history),
                      qp_attempts=sum(len(row["trials"]) for row in history),
                      candidate_evaluations=sum(trial["candidate_evaluated_with_derivatives"] for row in history for trial in row["trials"]),
                      rejected_evaluated_candidates=sum(trial["candidate_evaluated_with_derivatives"] and not trial["accepted"]
                                                        for row in history for trial in row["trials"]))
    record("completed_method_run", {key: value for key, value in result.items() if key != "history"})
    return result


def paired_summary(runs, protocol):
    pairs = []
    for block in protocol["paired_orders"]:
        members = {run["method"]: run for run in runs if run["case"] == block["case"] and run["replicate"] == block["replicate"]}
        if len(members) != 2:
            pairs.append({**block, "complete": False, "qualified_common_quality": False})
            continue
        left, right = members["adjoint_adam"], members["box_gn"]
        identical_targets = left["teacher_observation_sha256"] == right["teacher_observation_sha256"]
        identical_baselines = left["baseline"] == right["baseline"]
        qualified = left["pass"] and right["pass"] and identical_targets and identical_baselines
        row = {**block, "complete": True, "qualified_common_quality": qualified,
               "identical_target_hashes": identical_targets, "identical_baselines": identical_baselines}
        if qualified:
            row["adam_over_box_end_to_end_ratio"] = (left["timings_seconds"]["fresh_start_to_heldout_validated_result"] /
                                                    right["timings_seconds"]["fresh_start_to_heldout_validated_result"])
            row["adam_over_box_first_train_gate_ratio"] = left["first_train_gate"]["seconds"] / right["first_train_gate"]["seconds"]
        pairs.append(row)
    case_summaries = []
    for case in protocol["cases"]:
        rows = [row for row in pairs if row["case"] == case["name"]]
        qualified = [row for row in rows if row["qualified_common_quality"]]
        summary = {"case": case["name"], "planned_timing_pairs": len(rows), "qualified_timing_pairs": len(qualified),
                   "learning_tasks": 1}
        if qualified:
            summary["median_paired_end_to_end_ratio"] = float(np.median([row["adam_over_box_end_to_end_ratio"] for row in qualified]))
            summary["range_paired_end_to_end_ratio"] = [min(row["adam_over_box_end_to_end_ratio"] for row in qualified),
                                                       max(row["adam_over_box_end_to_end_ratio"] for row in qualified)]
        case_summaries.append(summary)
    return {"pairs": pairs, "cases": case_summaries}


def run(args, checkpoint):
    started = min(ENTRY_TIME, getattr(args, "payload_started", ENTRY_TIME))
    protocol = json.loads(args.protocol.read_text())
    box_spec = json.loads(args.box_protocol.read_text())
    manifest = json.loads(args.manifest.read_text())
    for name, digest in manifest["files_sha256"].items():
        if sha(HERE.parent / name) != digest:
            raise ValueError("frozen source hash mismatch: " + name)
    assert protocol["frozen_before_confirmation_execution"] and len(protocol["cases"]) == 2
    assert box_spec["outer_iterations"] == protocol["box_gn"]["maximum_outer_iterations"] == 16
    assert protocol["adjoint_adam"]["maximum_updates"] == 128
    assert protocol["observed_steps"] == [8, 16, 32, 64] and protocol["steps"] == 64
    assert sha(args.box_protocol) == protocol["source_sha256"]["unchanged_box_protocol"]
    for label, path in (("generator", HERE / "freeze_confirmation.py"),
                        ("table", args.table), ("independent_field", HERE / "independent_review.py"),
                        ("box_qp", HERE / "box_qp.py")):
        if sha(path) != protocol["source_sha256"][label]:
            raise ValueError("protocol source mismatch: " + label)
    common_setup_seconds = time.perf_counter() - started
    preflight = verify(args.table, args.historical_protocol, args.archived_result,
                       protocol["initial_gradient_check"]["historical_torch_absolute_tolerance"])
    if not preflight["pass"]:
        raise ValueError("historical independent Torch preflight failed")
    stage = time.perf_counter()
    qp_check = fixed_self_check()
    qp_check_seconds = time.perf_counter() - stage
    if not qp_check["pass"]:
        raise ValueError("box-QP fixed check failed")
    checkpoint("setup", {"protocol_sha256": sha(args.protocol), "manifest_sha256": sha(args.manifest),
                         "historical_preflight": preflight, "qp_check": qp_check})
    cases = {case["name"]: case for case in protocol["cases"]}
    runs = []
    for block in protocol["paired_orders"]:
        for method in block["order"]:
            if time.perf_counter() - started >= protocol["whole_payload_budget_seconds"]:
                break
            result = one_run(method, cases[block["case"]], block["replicate"], protocol,
                             box_spec, args.table, started, checkpoint)
            runs.append(result)
        if time.perf_counter() - started >= protocol["whole_payload_budget_seconds"]:
            break
    summary = paired_summary(runs, protocol)
    checks = {"historical_gradient_preflight": preflight["pass"], "qp_check": qp_check["pass"],
              "all_planned_runs_completed": len(runs) == 12,
              "all_runs_common_train_and_heldout_quality": bool(runs) and all(row["pass"] for row in runs),
              "all_pairs_identical_targets_and_baselines": all(row.get("identical_target_hashes", False)
                                                                and row.get("identical_baselines", False) for row in summary["pairs"])}
    return {"schema": "hcsn-prospective-confirmation-result-v1", "checks": checks,
            "pass": all(checks.values()), "status": "pass" if all(checks.values()) else ("budget_partial" if len(runs) < 12 else "quality_fail"),
            "source_sha256": {"protocol": sha(args.protocol), "manifest": sha(args.manifest), **manifest["files_sha256"]},
            "runtime": {"python": platform.python_version(), "numpy": np.__version__, "device": "cpu",
                        "dtype": "float64", "thread_environment": {key: os.environ[key] for key in
                            ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}},
            "shared_costs_seconds": {"payload_import_and_frozen_input_setup": common_setup_seconds,
                                      "historical_gradient_preflight": preflight["seconds"],
                                      "fixed_qp_check": qp_check_seconds},
            "historical_preflight": preflight, "qp_check": qp_check, "runs": runs, "summary": summary,
            "payload_entry_to_completed_result_seconds": time.perf_counter() - started,
            "peak_process_resident_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "cost_scope": protocol["timing_contract"], "claim_policy": protocol["claim_policy"],
            "natural_data_training": False, "foundation_model_claim": False,
            "from_scratch_weight_editing_claim": False, "timing_repetitions_are_new_learning_tasks": False}


def main(argv=None, payload_started=None):
    parser = argparse.ArgumentParser()
    for name in ("protocol", "box-protocol", "manifest", "table", "historical-protocol", "archived-result", "output", "progress"):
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
                         ("case", "replicate", "method", "iteration", "post_update_train_mse", "status")}}, allow_nan=False), flush=True)
    try:
        result = run(args, checkpoint)
    except Exception as exc:
        result = {"schema": "hcsn-prospective-confirmation-result-v1", "status": "execution_fail", "pass": False,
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
