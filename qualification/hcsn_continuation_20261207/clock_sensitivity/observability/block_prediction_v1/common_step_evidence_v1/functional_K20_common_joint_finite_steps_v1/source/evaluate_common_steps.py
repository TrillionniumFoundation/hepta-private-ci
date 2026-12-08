"""One fixed grid on eight already sealed common directions; no new direction."""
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

import common_step_evidence as evidence
import common_step_inputs as inputs
import common_step_trial as trial
from evaluate_joint_steps import restore
import k20_inputs as original
import step_journal as journal


def run_point(point, reader, output, commit, cost, state):
    began, cpu, before_point = time.perf_counter(), time.process_time(), dict(cost)
    directory = output / point["point"]
    directory.mkdir()
    row = {"point": point["point"], "seed": point["seed"], "model": point["model"],
        "common_direction_evidence": point["common_direction_evidence"],
        "original_initial": point["original_initial"], "source_commit": commit,
        "status": "HOLD_INCOMPLETE_POINT", "selected_alpha": None,
        "trials": [{"alpha": alpha, "status": "NOT_EXECUTED"} for alpha in trial.ALPHAS]}
    state["rows"].append(row)
    before = dict(cost)
    step, arrays = evidence.begin(directory / "initial", {"source_commit": commit,
        "point": point["point"], "original_K20_manifest_sha256": point["original_K20_manifest_sha256"],
        "original_checkpoint_metadata": point["checkpoints"], "common_direction": point["common_direction_evidence"],
        "new_initial_fit_or_direction": False}, cost, state)
    baseline, units, selected, selected_index = None, None, None, None
    original_arrays = arrays
    # Source/decode identity failures stop the run; they are not a candidate
    # numerical rejection that may silently proceed to another point.
    loaded, target = reader.load_next(arrays)
    if loaded["point"] != point["point"]:
        raise ValueError("fixed common point consume order")
    try:
        g, baseline, units, checks = restore(point, target, arrays, cost)
        mapped = arrays["common_mapped_direction"]
        initial = {"status": "SAME_ORIGINAL_POINT_RECONSTRUCTED", "initial": baseline[1],
            "identity_linf_checks": checks, "common_gradient_dot": point["common_gradient_dot"],
            "old_GN_gradient_dot_historical_only": point["original_gradient_dot"], "new_fit_or_direction": False}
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
                "common_direction_manifest": point["common_direction_evidence"]["metadata"]["MANIFEST.json"]["sha256"],
                "previous_trial_is_not_start": True, "new_direction": False}, cost, state)
            candidate, event = trial.run(g, baseline, point["original_initial"], mapped,
                point["common_gradient_dot"], alpha, cost, arrays)
            row["trials"][index] = event
            evidence.finish(step, event, arrays, cost, before, state, 2 * 1024 * 1024)
            event["cost_including_checkpoint"] = evidence.difference(cost, before)
            if event["status"] == "STOP_NUMERICAL_FAILURE":
                cost["joint_point_numeric_stops"] += 1
                break
            if event["joint_accepted"] and selected_index is None:
                selected, selected_index = candidate, index
        # This checks the originally consumed bytes, not a newly computed direction.
        state["active"] = {"directory": str(directory / "direction_postcheck"),
            "intent": {"point": point["point"], "phase": "original_direction_postcheck"},
            "event": {"status": "POSTCHECK_ATTEMPTED"}, "arrays": original_arrays}
        reader.postcheck(point, original_arrays)
        state["active"] = None
        row["complete_common_direction_bytes_unchanged_after_trials"] = True
        complete = all(event["status"] in ("PASS_FINITE_J_AND_ALL_PROTECTIONS", "REJECTED_FINITE_JOINT_GATE")
            for event in row["trials"])
        if complete and selected_index is not None:
            row.update({"status": "RESEARCH_CANDIDATE_AT_LARGEST_PASSING_ALPHA", "selected_alpha": trial.ALPHAS[selected_index],
                "selected_trial_index": selected_index,
                "selected_trial_manifest_sha256": row["trials"][selected_index]["checkpoint"]["manifest_sha256"]})
            cost["selected_points"] += 1
        else:
            selected, selected_index = baseline, None
            row["status"] = "ALL_HOLD_COMPLETE_GRID" if complete else "HOLD_NUMERICAL_STOP_INCOMPLETE_GRID"
    else:
        row["status"] = "HOLD_INITIAL_RESTORE_FAILED"
    before = dict(cost)
    step, arrays = evidence.begin(directory / "final", {"source_commit": commit,
        "point": point["point"], "no_new_fit": True, "selection_rule": "largest passing alpha after all five sealed finite returns"}, cost, state)
    if selected is not None:
        original.retain(arrays, "final", {**selected[0], **selected[2]}, cost)
        original.retain(arrays, "frozen_units", units, cost)
    final = {"status": row["status"], "selected_alpha": row["selected_alpha"], "selected_trial_index": selected_index,
        "final": None if selected is None else selected[1], "initial_manifest_sha256": initial_receipt["manifest_sha256"],
        "trials": [{"alpha": event["alpha"], "status": event["status"], "joint_accepted": event.get("joint_accepted"),
            "checkpoint": event.get("checkpoint")} for event in row["trials"]],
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
            any(os.environ.get(key) != "1" for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise RuntimeError("same original runtime and single BLAS required")
    if len(args.source_commit) != 40 or any(char not in "0123456789abcdef" for char in args.source_commit):
        raise ValueError("exact frozen source commit")
    sources = evidence.check_sources(args.source_manifest_sha256, cost)
    journal.write_new(args.output / "RUN_INTENT.json", journal.encode({"schema": "hepta.sealed-common-direction-finite-step.v1",
        "source_commit": args.source_commit, "source_manifest_sha256": args.source_manifest_sha256,
        "alphas": trial.ALPHAS, "all_eight_points": inputs.ROSTER, "caps": evidence.CAPS,
        "previous_GN_grid_is_revealed_history": True, "new_future_or_direction": 0, "no_automatic_reexecution": True}), cost)
    reader = inputs.CommonStepReader(cost, state["input_audit"])
    plan = reader.prepare(Path(__file__).parent, state["preflight_arrays"])
    journal.write_new(args.output / "SOURCE_AND_INPUTS.json", journal.encode({"source_manifest": sources,
        "frozen_input_plan": plan, "input_audit_before_points": state["input_audit"], "cost_before_points": dict(cost)}), cost)
    common_cost = dict(cost)
    for point in plan["points"]:
        run_point(point, reader, args.output, args.source_commit, cost, state)
    if len(state["rows"]) != 8 or reader.point_index != 8:
        raise RuntimeError("complete original eight-point attempts required")
    if evidence.check_sources(args.source_manifest_sha256, cost) != sources or os.path.lexists(inputs.REMOTE / "observability_train_v1"):
        raise RuntimeError("source or original UNKNOWN frontier changed: quarantine entire result")
    evidence.require_caps(cost)
    result = {"schema": "hepta.sealed-common-direction-finite-step-results.v1", "source_commit": args.source_commit,
        "source_manifest_sha256": args.source_manifest_sha256, "rows": state["rows"], "input_audit": state["input_audit"],
        "caps": evidence.CAPS, "common_cost_before_points": common_cost, "cost_before_summary_io": dict(cost),
        "new_future_teacher_encoder_kernel_science_N": 0, "new_direction_gradient_curvature": 0,
        "prior_common_KKT_solves": 504, "old_named_fits": 832, "old_block_fits": 424,
        "known_named_fits_including_this_run": 832 + cost["completed_solves"],
        "known_block_fits_including_this_run": 424 + cost["completed_solves"],
        "original_UNKNOWN_execution_effect_and_cost": "UNKNOWN", "old_K3_step_timings": "MISSING",
        "old_clock": "5 observed + 1 UNKNOWN", "interval_certificate": False,
        "original_UNKNOWN_directory_absent_after": True, "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "cost_interpretation": {"all_rejected_trials_paid": True, "same_rule_not_equal_compute": True,
            "component_timers_overlap": True, "old_math_failure_subtimers_incomplete_total_wall_CPU_retained": True,
            "previous_GN_40_grid_is_revealed_history_not_new_blind_comparison": True},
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
    print(json.dumps(journal.json_ready({"status": "COMPLETED_FIXED_EIGHT_POINT_ATTEMPTS", "source_commit": args.source_commit,
        "rows": [{"point": row["point"], "status": row["status"], "selected_alpha": row["selected_alpha"], "final": row["final"]["final"],
            "trials": [{"alpha": event["alpha"], "status": event["status"]} for event in row["trials"]],
            "cost": row["cost_including_all_checkpoints"]} for row in state["rows"]],
        "cost_including_summary_io": cost, "wall_seconds_including_summary_io": time.perf_counter() - began,
        "CPU_seconds_including_summary_io": time.process_time() - cpu, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "new_future": 0, "authority": "UNANCHORED", "adoption": "HOLD"}), allow_nan=False))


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
        active = state["active"]
        failure = {"error": repr(error), "cost": cost, "rows": state["rows"], "input_audit": state["input_audit"],
            "active_directory": None if active is None else active["directory"],
            "active_intent": None if active is None else active["intent"], "active_return": None if active is None else active["event"],
            "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu,
            "output_created_by_this_run": state["output_created_by_this_run"], "quarantine": True,
            "no_automatic_reexecution": True, "new_future": 0, "pid": os.getpid()}
        print(json.dumps(journal.json_ready(failure), allow_nan=False), flush=True)
        if state["output_created_by_this_run"]:
            try:
                retained = state["preflight_arrays"] if active is None else active["arrays"]
                capture_began, capture_cpu = time.perf_counter(), time.process_time()
                buffer = io.BytesIO()
                np.savez_compressed(buffer, **retained)
                cost["failure_return_raw_bytes"] = sum(value.nbytes for value in retained.values())
                cost["failure_return_encode_wall_seconds"] = time.perf_counter() - capture_began
                cost["failure_return_encode_CPU_seconds"] = time.process_time() - capture_cpu
                journal.write_new(args.output / "PARTIAL_LAST_RETURN.npz", buffer.getvalue(), cost)
                journal.write_new(args.output / "FAILURE.json", journal.encode(failure), cost)
                journal.sync_directory(args.output)
            except BaseException as preservation_error:
                print(json.dumps(journal.json_ready({"original_failure": failure, "preservation_error": repr(preservation_error),
                    "durable_partial_status": "UNKNOWN", "current_cost": cost}), allow_nan=False), flush=True)
        raise
