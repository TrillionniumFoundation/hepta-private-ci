"""One fixed five-step grid on all eight original directions; TRAIN only."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

import block_math as math
import joint_step_evidence as evidence
import joint_step_inputs as inputs
import joint_step_trial as trial
import k20_inputs as original
import step_journal as journal


def restore(point, target, arrays, cost):
    model = {key: arrays["original_model__" + key].copy() for key in original.MODEL_KEYS}
    units = {key: arrays["frozen_units__" + key] for key in ("channel", "full_scale", "target_scale", "output_scale")}
    original.retain(arrays, "restored_model", model, cost)
    original.retain(arrays, "restored_units", units, cost)
    began = time.perf_counter()
    try:
        native = np.stack([arrays["native_" + dt] for dt in ("0.025", "0.0125")])
        g = math.geometry(native, target, units["channel"], units["full_scale"], units["target_scale"], units["output_scale"])
        cost["unit_conversion_positions"] += sum(v.size for v in g.values())
    finally:
        cost["unit_conversion_seconds"] += time.perf_counter() - began
    current, saved = math.evaluate(g, math.products(model, cost), model["slow"], cost, arrays)
    checks = {}
    for key in original.EVAL_KEYS:
        cost["identity_comparison_positions"] += saved[key].size
        checks[key] = original.compare(saved[key], arrays["initial__" + key], "same_original_initial_" + key)
    for key in ("J", "data", "mesh", "ridge", "risk_per_view_output", "risk_per_view_family", "risk_per_family"):
        cost["identity_comparison_positions"] += np.asarray(current[key]).size
        checks[key] = original.compare(current[key], point["original_initial"][key], "same_original_initial_" + key)
    original.retain(arrays, "reconstructed", {**model, **saved}, cost)
    return g, (model, current, saved), units, checks


def run_point(point, reader, output, commit, cost, state):
    began, cpu, before_point = time.perf_counter(), time.process_time(), dict(cost)
    directory = output / point["point"]
    directory.mkdir()
    row = {"point": point["point"], "seed": point["seed"], "model": point["model"],
        "historical_alpha_one_not_a_new_candidate": point["original_alpha_one_historical_only"],
        "original_initial": point["original_initial"], "source_commit": commit,
        "status": "HOLD_INCOMPLETE_POINT", "selected_alpha": None,
        "trials": [{"alpha": a, "status": "NOT_EXECUTED"} for a in trial.ALPHAS]}
    state["rows"].append(row)
    before = dict(cost)
    step, arrays = evidence.begin(directory / "initial", {"source_commit": commit,
        "point": point["point"], "original_K20_manifest_sha256": point["original_K20_manifest_sha256"],
        "original_checkpoint_metadata": point["checkpoints"], "new_initial_fit": False}, cost, state)
    baseline, units, selected, selected_index = None, None, None, None
    try:
        loaded, target = reader.load_next(arrays)
        if loaded["point"] != point["point"]:
            raise ValueError("fixed point consume order")
        g, baseline, units, checks = restore(point, target, arrays, cost)
        mapped = arrays["mapped_direction"]
        initial = {"status": "SAME_ORIGINAL_POINT_RECONSTRUCTED", "initial": baseline[1],
            "identity_linf_checks": checks, "new_fit": False}
    except (ArithmeticError, ValueError, np.linalg.LinAlgError) as error:
        initial = {"status": "STOP_INITIAL_NUMERICAL_OR_IDENTITY_FAILURE", "error": repr(error)}
        cost["joint_point_numeric_stops"] += 1
    initial_receipt = evidence.finish(step, initial, arrays, cost, before, state, 2 * 1024 * 1024)
    row["initial"] = initial
    row["initial_cost_including_checkpoint"] = evidence.difference(cost, before)
    if initial["status"] == "SAME_ORIGINAL_POINT_RECONSTRUCTED":
        for index, alpha in enumerate(trial.ALPHAS):
            before = dict(cost)
            step, arrays = evidence.begin(directory / f"trial{index + 1:02d}", {"source_commit": commit,
                "point": point["point"], "alpha": alpha, "original_start_manifest": initial_receipt["manifest_sha256"],
                "previous_trial_is_not_start": True, "new_direction": False}, cost, state)
            candidate, event = trial.run(g, baseline, point["original_initial"], mapped,
                point["original_gradient_dot"], alpha, cost, arrays)
            row["trials"][index] = event
            evidence.finish(step, event, arrays, cost, before, state, 2 * 1024 * 1024)
            event["cost_including_checkpoint"] = evidence.difference(cost, before)
            if event["status"] == "STOP_NUMERICAL_FAILURE":
                cost["joint_point_numeric_stops"] += 1
                break
            if event["joint_accepted"] and selected_index is None:
                selected, selected_index = candidate, index
        complete = all(e["status"] in ("PASS_FINITE_J_AND_ALL_PROTECTIONS", "REJECTED_FINITE_JOINT_GATE")
            for e in row["trials"])
        if complete and selected_index is not None:
            row.update({"status": "RESEARCH_CANDIDATE_AT_LARGEST_PASSING_ALPHA",
                "selected_alpha": trial.ALPHAS[selected_index], "selected_trial_index": selected_index,
                "selected_trial_manifest_sha256": row["trials"][selected_index]["checkpoint"]["manifest_sha256"]})
            cost["selected_points"] += 1
        else:
            selected, selected_index = baseline, None
            row["status"] = "ALL_HOLD_COMPLETE_GRID" if complete else "HOLD_NUMERICAL_STOP_INCOMPLETE_GRID"
    else:
        row["status"] = "HOLD_INITIAL_RESTORE_FAILED"
    before = dict(cost)
    step, arrays = evidence.begin(directory / "final", {"source_commit": commit,
        "point": point["point"], "no_new_fit": True, "selection_rule": "largest passing alpha only after all five finite trials"}, cost, state)
    if selected is not None:
        original.retain(arrays, "final", {**selected[0], **selected[2]}, cost)
        original.retain(arrays, "frozen_units", units, cost)
    final = {"status": row["status"], "selected_alpha": row["selected_alpha"],
        "selected_trial_index": selected_index, "final": None if selected is None else selected[1],
        "initial_manifest_sha256": initial_receipt["manifest_sha256"],
        "trials": [{"alpha": e["alpha"], "status": e["status"], "joint_accepted": e.get("joint_accepted"),
            "checkpoint": e.get("checkpoint")} for e in row["trials"]],
        "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED"}
    evidence.finish(step, final, arrays, cost, before, state, 1024 * 1024)
    row.update({"final": final, "cost_including_all_checkpoints": evidence.difference(cost, before_point),
        "wall_seconds_including_all_checkpoints": time.perf_counter() - began,
        "CPU_seconds_including_all_checkpoints": time.process_time() - cpu})


def main(args, cost, state):
    began, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    state["output_created_by_this_run"] = True
    if sys.version_info[:3] != (3, 14, 4) or np.__version__ != "2.3.5" or sys.byteorder != "little" or \
            any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise RuntimeError("same original runtime and single-thread BLAS required")
    if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
        raise ValueError("exact frozen source commit")
    sources = evidence.check_sources(args.source_manifest_sha256, cost)
    journal.write_new(args.output / "RUN_INTENT.json", journal.encode({"schema": "hepta.original-GN-joint-finite-step.v1",
        "source_commit": args.source_commit, "source_manifest_sha256": args.source_manifest_sha256,
        "alphas": trial.ALPHAS, "all_eight_points": inputs.ROSTER, "caps": evidence.CAPS,
        "original_alpha_one_historical_only": True, "new_future": 0, "new_direction": 0,
        "no_automatic_reexecution": True}), cost)
    reader = inputs.JointStepReader(cost, state["input_audit"])
    plan = reader.prepare(Path(__file__).parent, state["preflight_arrays"])
    journal.write_new(args.output / "SOURCE_AND_INPUTS.json", journal.encode({"source_manifest": sources,
        "frozen_input_plan": plan, "input_audit_before_points": state["input_audit"],
        "cost_before_points": dict(cost)}), cost)
    common_cost = dict(cost)
    for point in plan["points"]:
        run_point(point, reader, args.output, args.source_commit, cost, state)
    if len(state["rows"]) != 8 or reader.point_index != 8:
        raise RuntimeError("complete frozen eight-point consumption required")
    if evidence.check_sources(args.source_manifest_sha256, cost) != sources or \
            (inputs.REMOTE / "observability_train_v1").exists():
        raise RuntimeError("source or original UNKNOWN frontier changed")
    evidence.require_caps(cost)
    result = {"schema": "hepta.original-GN-joint-finite-step-results.v1", "source_commit": args.source_commit,
        "source_manifest_sha256": args.source_manifest_sha256, "rows": state["rows"],
        "input_audit": state["input_audit"], "caps": evidence.CAPS, "common_cost_before_points": common_cost,
        "cost_before_summary_io": dict(cost), "new_future": 0, "new_teacher": 0, "new_encoder_or_kernel": 0,
        "new_scientific_cohort": 0, "new_direction": 0, "new_gradient_or_curvature": 0,
        "old_named_fits": 792, "old_block_fits": 384,
        "known_named_fits_including_this_run": 792 + cost["completed_solves"],
        "known_block_fits_including_this_run": 384 + cost["completed_solves"],
        "original_unknown_execution_effect_and_cost": "UNKNOWN", "old_K3_step_timings": "MISSING",
        "old_clock_observed": 5, "old_clock_unknown": 1, "numerical_interval_certificate": False,
        "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "cost_interpretation": {"all_rejected_trials_paid": True, "all_five_queries_same_rule_for_both_backends": True,
            "fit_count_is_not_equal_compute": True, "reported_component_timers_overlap": True,
            "old_math_failure_subtimers_can_be_incomplete_total_wall_and_CPU_retained": True,
            "original_alpha_one_is_posthoc_history_not_blind_comparison": True},
        "python": sys.version, "numpy": np.__version__, "pid": os.getpid(),
        "wall_seconds_before_summary_io": time.perf_counter() - began, "CPU_seconds_before_summary_io": time.process_time() - cpu}
    journal.write_new(args.output / "RESULTS.json", journal.encode(result), cost)
    members = {}
    for path in sorted(args.output.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            members[str(path.relative_to(args.output))] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            cost["summary_member_bytes_read_and_hashed"] = cost.get("summary_member_bytes_read_and_hashed", 0) + len(raw)
    journal.write_new(args.output / "MANIFEST.json", journal.encode(members), cost)
    journal.sync_directory(args.output)
    print(json.dumps({"status": "COMPLETED_FIXED_EIGHT_POINT_ATTEMPTS", "source_commit": args.source_commit,
        "rows": [{"point": r["point"], "status": r["status"], "selected_alpha": r["selected_alpha"],
            "final": r["final"]["final"], "trials": [{"alpha": t["alpha"], "status": t["status"]} for t in r["trials"]],
            "cost": r["cost_including_all_checkpoints"]} for r in state["rows"]],
        "cost_including_summary_io": cost, "wall_seconds_including_summary_io": time.perf_counter() - began,
        "CPU_seconds_including_summary_io": time.process_time() - cpu,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "new_future": 0,
        "authority": "UNANCHORED", "adoption": "HOLD"}, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    cost = evidence.new_cost()
    state = {"output_created_by_this_run": False, "active": None, "rows": [], "input_audit": {}, "preflight_arrays": {}}
    began, cpu = time.perf_counter(), time.process_time()
    try:
        main(args, cost, state)
    except BaseException as error:
        if state["output_created_by_this_run"]:
            active = state["active"]
            retained = state["preflight_arrays"] if active is None else active["arrays"]
            capture_began, capture_cpu = time.perf_counter(), time.process_time()
            buffer = io.BytesIO()
            np.savez_compressed(buffer, **retained)
            cost["failure_return_raw_bytes"] = sum(v.nbytes for v in retained.values())
            cost["failure_return_encode_wall_seconds"] = time.perf_counter() - capture_began
            cost["failure_return_encode_CPU_seconds"] = time.process_time() - capture_cpu
            journal.write_new(args.output / "PARTIAL_LAST_RETURN.npz", buffer.getvalue(), cost)
            journal.write_new(args.output / "FAILURE.json", journal.encode({"error": repr(error),
                "cost": cost, "rows": state["rows"], "input_audit": state["input_audit"],
                "active_directory": None if active is None else active["directory"],
                "active_intent": None if active is None else active["intent"],
                "active_return": None if active is None else active["event"],
                "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu,
                "no_automatic_reexecution": True, "new_future": 0, "pid": os.getpid()}), cost)
            journal.sync_directory(args.output)
        raise
