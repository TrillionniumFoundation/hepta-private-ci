"""Frozen TRAIN-only comparison; one create-only run, no resumption or future."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

import block_math as math
import gn_branches as branches
import gn_inputs as inputs
import k20_diagnostics as diagnostics
import k20_inputs as original
import step_journal as journal

CAPS = {"attempted_solves": 96, "attempted_A": 72, "attempted_B": 24, "lstsq_invocations": 96,
    "attempted_rank_svd": 72, "attempted_qr": 72, "objective_evaluations": 176,
    "direction_attempts": 8, "direction_cholesky_calls": 8, "direction_triangle_calls": 16,
    "direction_kron_calls": 8, "gn_trial_attempts": 48, "gn_trial_accepted": 8,
    "decoded_arrays": 274, "decoded_target_scalar_positions": 2048,
    "decoded_cache_label_derived_positions": 45600}


def check_sources(expected, cost):
    began = time.perf_counter()
    here = Path(__file__).parent
    raw = (here / "GN_RUN_SOURCE_PINS.json").read_bytes()
    cost["source_sha_bytes"] += len(raw)
    cost["source_sha_files"] += 1
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("frozen_outer_source_manifest")
    records = json.loads(raw)
    for name, info in records["files"].items():
        if Path(name).name != name or (here / name).is_symlink():
            raise ValueError("flat_owned_source_packet")
        value = (here / name).read_bytes()
        cost["source_sha_bytes"] += len(value)
        cost["source_sha_files"] += 1
        if len(value) != info["bytes"] or hashlib.sha256(value).hexdigest() != info["sha256"]:
            raise ValueError("frozen_source_bytes_" + name)
    cost["source_sha_seconds"] += time.perf_counter() - began
    return records


def require_caps(cost, gradient_cost):
    for key, cap in CAPS.items():
        if cost[key] > cap:
            raise RuntimeError("frozen_operation_cap_" + key)
    if gradient_cost["gradient_points"] > 16:
        raise RuntimeError("frozen_final_gradient_cap")


def restore_start(point, directory, commit, cost, state):
    before = dict(cost)
    began = time.perf_counter()
    old = point["original_arrays"]
    units = {key: old["frozen_units__" + key] for key in ("channel", "full_scale", "target_scale", "output_scale")}
    step, arrays = branches.begin(directory / "initial", {"source_commit": commit,
        "original_K20_manifest_sha256": point["endpoint"]["manifest_sha256"], "new_start_fit": False}, cost, state)
    model = {key: old["final__" + key].copy() for key in original.MODEL_KEYS}
    original.retain(arrays, "original_model", model, cost)
    original.retain(arrays, "original_units", units, cost)
    converted = time.perf_counter()
    g = math.geometry(point["native"], point["target"], units["channel"], units["full_scale"], units["target_scale"], units["output_scale"])
    cost["source_unit_conversion_seconds"] += time.perf_counter() - converted
    cost["source_unit_conversion_positions"] += sum(value.size for value in g.values())
    current, saved = math.evaluate(g, math.products(model, cost), model["slow"], cost, arrays)
    checks = {key: original.compare(saved[key], old["final__" + key], "same_K20_" + key) for key in original.EVAL_KEYS}
    for key in ("J", "data", "mesh", "ridge"):
        checks[key] = original.compare(current[key], point["original_result"]["final"][key], "same_K20_" + key)
    original.retain(arrays, "initial", {**model, **saved}, cost)
    original.retain(arrays, "frozen_units", units, cost)
    event = {"phase": "exact_original_K20_restore", "initial": current, "same_point_checks": checks,
        "new_predictive_fits": 0, "source_manifest_sha256": point["endpoint"]["manifest_sha256"]}
    prior = branches.finish(step, event, arrays, cost, before, state)
    event["seconds_including_checkpoint"] = time.perf_counter() - began
    return g, (model, current, saved), event, prior


def main(args, cost, gradient_cost, state):
    began, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    state["output_created_by_this_run"] = True
    if sys.version_info[:3] != (3, 14, 4) or np.__version__ != "2.3.5" \
            or any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise RuntimeError("same_original_python_numpy_and_single_thread")
    if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
        raise ValueError("exact_source_commit")
    sources = check_sources(args.source_manifest_sha256, cost)
    journal.write_new(args.output / "RUN_INTENT.json", journal.encode({"schema": "hepta.K20-GN-BCD-TRAIN.v1",
        "source_commit": args.source_commit, "source_manifest_sha256": args.source_manifest_sha256,
        "caps": CAPS, "all_original_eight_endpoints": True, "methods": ["GN", "BCD"],
        "new_future": 0, "no_automatic_reexecution": True}), cost)
    checks, reads = [], []
    points, provenance = inputs.load_all(cost, checks, reads)
    rows = state["rows"]
    for point in points:
        endpoint = point["endpoint"]
        name = f"{endpoint['seed']}__{endpoint['model']}"
        directory = args.output / name
        directory.mkdir()
        row = {"seed": endpoint["seed"], "model": endpoint["model"], "methods": {}}
        rows.append(row)
        common_before = dict(cost)
        g, baseline, initial, original_prior = restore_start(point, directory, args.source_commit, cost, state)
        row["initial_checkpoint"] = initial
        row["common_initial_cost"] = inputs.difference(cost, common_before)
        for method in ("GN", "BCD"):
            started, process = time.perf_counter(), time.process_time()
            method_before, gradient_before = dict(cost), dict(gradient_cost)
            path = directory / method
            if method == "GN":
                returned = branches.run_gn(path, g, baseline, point["cache"], original_prior, args.source_commit, cost, state)
            else:
                returned = branches.run_bcd(path, g, baseline, original_prior, args.source_commit, cost, state)
            # Preserve the observed method outcome before any final diagnostic.
            row["methods"][method] = returned[3]
            reported = branches.final_report(path, g, baseline[1], returned, point, args.source_commit, cost, gradient_cost, state)
            reported["cost_including_all_checkpoints"] = inputs.difference(cost, method_before)
            reported["gradient_cost"] = inputs.difference(gradient_cost, gradient_before)
            reported["seconds_including_all_checkpoints"] = time.perf_counter() - started
            reported["process_seconds_including_all_checkpoints"] = time.process_time() - process
            row["methods"][method] = reported
            require_caps(cost, gradient_cost)
    if len(rows) != 8 or any(set(r["methods"]) != {"GN", "BCD"} for r in rows):
        raise RuntimeError("complete_fixed_eight_by_two_roster")
    trailing_before = dict(cost)
    before_sources = check_sources(args.source_manifest_sha256, cost)
    if before_sources != sources or not inputs.k20.original_unknown_absent():
        raise RuntimeError("source_or_original_UNKNOWN_frontier_changed")
    unique = {r["path"]: r for r in checks}
    trailing = []
    for path, pin in unique.items():
        inputs.k20.verified(Path(path), pin["sha256"], cost, trailing, pin["bytes"])
    trailing_cost = inputs.difference(cost, trailing_before)
    result = {"schema": "hepta.K20-single-GN-versus-three-BCD-TRAIN.v1", "source_commit": args.source_commit,
        "source_manifest_sha256": args.source_manifest_sha256, "rows": rows, "caps": CAPS,
        "cost_before_summary_io": dict(cost), "gradient_cost": gradient_cost, "input_checks": checks,
        "trailing_input_checks": trailing, "trailing_input_cost": trailing_cost, "array_reads": reads, "provenance": provenance,
        "cost_allocation": {"physical_executions_counted_once": True, "new_common_fraction_per_method_point": [1, 16],
            "new_GN_only_cache_fraction_per_GN_point": [1, 8], "historical_curvature_fraction_per_GN_point": [1, 8],
            "historical_QR_bound_fraction_per_method_point": [1, 16], "raw_per_point_costs_also_preserved": True,
            "cache_present_incremental_and_conditional_inclusive_both_required": True,
            "conditional_inclusive_does_not_mean_whole_project_cost": True,
            "overlapping_component_timers_must_not_be_summed": True},
        "new_future_arrays_read": 0, "new_teacher_calls": 0, "new_encoder_or_kernel_steps": 0,
        "new_scientific_cohorts": 0, "retention": "NOT_ASSESSED", "authority": "UNANCHORED", "adoption": "HOLD",
        "original_unknown_execution_and_cost": "UNKNOWN", "old_K3_unpersisted_step_times": "MISSING",
        "old_clock_observed": 5, "old_clock_unknown": 1, "numerical_interval_certificate": False,
        "python": sys.version, "numpy": np.__version__, "pid": os.getpid(),
        "seconds_before_summary_io": time.perf_counter() - began, "process_seconds_before_summary_io": time.process_time() - cpu}
    journal.write_new(args.output / "RESULTS.json", journal.encode(result), cost)
    members = {str(p.relative_to(args.output)): {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in args.output.rglob("*") if p.is_file()}
    journal.write_new(args.output / "MANIFEST.json", journal.encode(members), cost)
    journal.sync_directory(args.output)
    returned = {"cost_including_summary_io": cost, "gradient_cost": gradient_cost,
        "seconds_including_summary_io": time.perf_counter() - began, "process_seconds_including_summary_io": time.process_time() - cpu,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "pid": os.getpid(),
        "source_commit": args.source_commit, "new_fits": cost["completed_solves"], "new_future": 0,
        "rows": [{"seed": r["seed"], "model": r["model"], "methods": {name: {"status": m["status"], "J": m["final"]["J"],
            "J_ratio_K20": m.get("K20_J_ratio"), "risk_family_ratio_K20": m.get("K20_risk_family_ratio"),
            "fits": m["cost_including_all_checkpoints"]["completed_solves"], "seconds": m["seconds_including_all_checkpoints"]}
            for name, m in r["methods"].items()}} for r in rows]}
    print(json.dumps(returned, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    cost = inputs.new_cost()
    gradient_cost = {key: 0 for key in diagnostics.GRADIENT_COST_KEYS}
    state = {"active": None, "rows": [], "output_created_by_this_run": False}
    try:
        main(args, cost, gradient_cost, state)
    except BaseException as error:
        if state["output_created_by_this_run"]:
            active = state["active"]
            if active is not None:
                with (args.output / "PARTIAL_LAST_RETURN.npz").open("xb") as out:
                    np.savez_compressed(out, **active["arrays"])
                    out.flush()
                    os.fsync(out.fileno())
            journal.write_new(args.output / "FAILURE.json", journal.encode({"error": repr(error), "cost": cost,
                "gradient_cost": gradient_cost, "rows": state["rows"],
                "active_directory": None if active is None else active["directory"], "new_future": 0,
                "active_intent": None if active is None else active["intent"],
                "active_return": None if active is None else active["event"],
                "no_automatic_reexecution": True, "pid": os.getpid()}), cost)
            journal.sync_directory(args.output)
        raise
