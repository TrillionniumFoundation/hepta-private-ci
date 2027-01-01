#!/usr/bin/env python3
"""Audit real saved Direct/preflight algebra; never launch a model or training.

Usage: audit_direct_algebra.py --execution DIR --protocol FILE --output NEWDIR
The output must be new and outside the immutable execution directory.
"""
import time

STARTED = time.perf_counter()
CPU_STARTED = time.process_time()

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

for THREAD_VARIABLE in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[THREAD_VARIABLE] = "1"

import numpy as np

from audit_direct_common import Audit, effective, prediction_arrays
from audit_direct_preflight import audit_preflight
from audit_direct_regression import audit_regression
from audit_direct_targets import audit_targets


def binary_rows(audit, path, width):
    data = audit.read(path)
    if len(data) % (8*width):
        raise ValueError("binary evidence has a partial scalar/row: " + str(path))
    values = np.frombuffer(data, dtype="<f8").reshape(-1, width)
    if len(values) > 10240 or not np.isfinite(values).all():
        raise ValueError("nonfinite or oversized binary evidence")
    return values


def row_evidence(audit, directory, name, summary):
    metadata = audit.json(directory / "EVIDENCE_ROWS.json")
    q_rows = binary_rows(audit, directory / "Q_ROWS.f64le", 2)
    rows = binary_rows(audit, directory / "COLLOCATION_ROWS.f64le", 9)
    audit.check(name+"/row_metadata", metadata["schema"] == "hepta.reflected-comparison.direct-row-evidence.v1"
        and metadata["expected_full_rows"] == 10240 and metadata["steps_per_example"] == 80
        and metadata["upper_cells"] == [4, 5, 6, 7] and metadata["partial_prefix_semantics"] is True
        and metadata["q_rows"]["width"] == 2 and metadata["collocation_rows"]["width"] == 9)
    audit.check(name+"/binary_row_counts", metadata["q_rows"]["rows"] == len(q_rows)
        and metadata["collocation_rows"]["rows"] == len(rows))
    counters = summary["counters"]
    target_counts = counters["targets"]
    audit.check(name+"/zero_new_native_task_derivatives", counters["additional_task_forwards"] == 0
        and counters["body_vjp_calls"] == 0 and counters["body_jvp_calls"] == 0)
    audit.check(name+"/q_row_counter", target_counts["finite_q_displacement_rows_retained"] == len(q_rows)
        and target_counts["constraint_rows"] in (len(q_rows), len(q_rows)+1))
    audit.check(name+"/design_row_counter", counters["finite_design_drive_rows_retained"] == len(rows)
        and counters["collocation_rows_per_cell"] == [len(rows[u::4]) for u in range(4)])
    audit.check(name+"/law_prefix_accounting", counters["forced_law_attempts"] == len(rows)//4
        and counters["forced_steps"] <= counters["forced_law_attempts"] <= counters["forced_steps"]+1)
    audit.check(name+"/phase_prefix_accounting", len(rows) <= counters["forced_phase_completed"] <= len(rows)+1
        and counters["forced_phase_completed"] <= counters["forced_phase_attempts"] <= counters["forced_phase_completed"]+1)
    if summary["usable"]:
        audit.check(name+"/complete_native_costs", len(q_rows) == len(rows) == 10240
            and counters["forced_steps"] == 2560 and counters["forced_phase_completed"] == 10240
            and target_counts["boundary_only_replay_rows"] == 10240
            and target_counts["head_ce_evaluations"] == 64 and target_counts["head_affine_readouts"] == 32
            and target_counts["output_error_evaluations"] == 32)
        audit.check(name+"/complete_native_solves", target_counts["head_solves"] == {
            "factorizations_attempted": 1, "factorizations_completed": 1,
            "right_hand_sides_attempted": 32, "right_hand_sides_completed": 32}
            and counters["ridge_solves"] == {"factorizations_attempted": 16, "factorizations_completed": 16,
                "right_hand_sides_attempted": 16, "right_hand_sides_completed": 16})
    return q_rows, rows


def audit_round(audit, execution, round_number, initializer, protocol):
    arm = execution / "direct_search"
    directory = arm / f"round_{round_number:02}"
    name = f"round{round_number:02}"
    parameter_path = arm / ("INITIAL.f64le" if round_number == 0 else f"UPDATE_{round_number-1:02}.f64le")
    parameters = audit.parameters(parameter_path)
    audit.check(name+"/frozen_head_bits", np.array_equal(parameters[76:].view(np.uint64), initializer[76:].view(np.uint64)))
    samples = audit.json(directory / "SAMPLES.json")
    baseline = prediction_arrays(audit.csv(directory / "BASELINE.csv"))
    indices, labels = baseline[:2]
    expected_indices = (37*(32*round_number+np.arange(32))+17) % 1000
    audit.check(name+"/batch_rows", len(indices) == len(samples) == 32)
    audit.check(name+"/sample_order", np.array_equal(indices, expected_indices)
        and [entry["sample"] for entry in samples] == indices.tolist()
        and [entry["label"] for entry in samples] == labels.tolist())
    direct = directory / "direct"
    summary = audit.json(direct / "DIRECT_SUMMARY.json")
    targets = audit.json(direct / "TARGETS.json")
    collocation = audit.json(direct / "COLLOCATION.json")
    regression = audit.json(direct / "REGRESSION.json")
    current = effective(parameters)
    direction_path = directory / "DIRECTION.json"
    if direction_path.is_file():
        direction = audit.json(direction_path)
        audit.close(name+"/current_effective", direction["current_effective"], current)
        current = np.asarray(direction["current_effective"], dtype=float)
        audit.check(name+"/usable_flag_binding", direction["usable"] == summary["usable"])
        if summary["usable"]:
            audit.close(name+"/driver_uncapped_binding", direction["uncapped"], summary["uncapped_effective_direction"])
    else:
        audit.check(name+"/missing_direction_requires_fatal", summary["fatal_invariant_failure"] is True)
    q_rows, rows = row_evidence(audit, direct, name, summary)
    target_report = audit_targets(audit, name, parameters, baseline, targets, q_rows, collocation, protocol)
    regression_report = audit_regression(audit, name, current, collocation, rows, regression, summary, protocol)
    counts = summary["counters"]
    audit.check(name+"/target_record_counters", counts["targets"]["examples_attempted"] == len(targets["examples"])
        and counts["targets"]["examples_completed"] == target_report["complete_target_records"])
    audit.check(name+"/regression_attempts", counts["regression_cells_attempted"] == len(regression["cells"]))
    work_path = directory / "DIRECT_WORK.json"
    if work_path.is_file():
        work = audit.json(work_path)
        audit.check(name+"/driver_counter_binding", work["operations"] == counts)
    return {"round": round_number, "native_usable": summary["usable"],
            "native_fatal": summary["fatal_invariant_failure"], "native_reason": summary["reason"],
            "target_algebra": target_report, "regression_algebra": regression_report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    execution, output = args.execution.resolve(), args.output.resolve()
    if not execution.is_dir() or output.exists() or output == execution or execution in output.parents:
        raise ValueError("execution must exist; output must be new and outside it")
    output.mkdir(parents=True, exist_ok=False)
    audit = Audit(execution)
    report = {"schema": "hepta.reflected-comparison.saved-direct-algebra-audit.v1",
        "complete": False, "rounds": [], "environment": {"python": sys.version,
            "numpy": np.__version__, "platform": platform.platform(), "BLAS_thread_environment": 1},
        "limits": ["Checks saved binary64 rows; no independent population-state or phase-field validation",
            "NumPy solves and CE calculations are new offline algebra work, not zero computation",
            "No network forward, new model finite difference, body gradient, training or candidate rollout",
            "Tolerance checks are floating-point consistency checks, not interval enclosures",
            "Candidate acceptance, complete frozen134/checkpoint audit and development analysis belong to the separate record audit"]}
    try:
        protocol = audit.json(args.protocol)
        if protocol["schema"] != "hepta.hcsn.reflected-comparison.execution-protocol.v1.20261221":
            raise ValueError("unexpected scientific protocol")
        for name in ("audit_direct_algebra.py", "audit_direct_common.py", "audit_direct_targets.py",
                     "audit_direct_regression.py", "audit_direct_preflight.py"):
            audit.read(Path(__file__).with_name(name))
        report["preflight"] = audit_preflight(audit, execution, protocol)
        initializer = audit.parameters(execution / "direct_search" / "INITIAL.f64le")
        for round_number in range(protocol["data"]["rounds"]):
            report["rounds"].append(audit_round(audit, execution, round_number, initializer, protocol))
        native_stage = audit.json(execution / "direct_search" / "SUMMARY.json")
        report["native_direct_stage_completed"] = native_stage.get("status") == "completed" and native_stage.get("complete") is True
        audit.check("direct_stage_completed", report["native_direct_stage_completed"]
                    and native_stage.get("passed") is True
                    and not any(item["native_fatal"] for item in report["rounds"]))
        report["complete"] = len(report["rounds"]) == 24
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error)}
    try:
        audit.unchanged_inputs()
    except BaseException as error:
        report["complete"] = False
        report["integrity_failure"] = {"type": type(error).__name__, "message": str(error)}
    report["operations"] = audit.operations
    report["linear_solve_records"] = audit.solve_records
    report["inputs"] = audit.inputs
    report["checks"] = len(audit.checks)
    report["failed_checks"] = sum(not item["passed"] for item in audit.checks)
    report["passed"] = report["complete"] and report["failed_checks"] == 0
    checks_path = output / "CHECKS.jsonl.gz"
    with gzip.open(checks_path, "wt", encoding="utf-8") as handle:
        for item in audit.checks:
            handle.write(json.dumps(item, allow_nan=False)+"\n")
    report["checks_artifact"] = {"file": checks_path.name, "bytes": checks_path.stat().st_size,
        "sha256": hashlib.sha256(checks_path.read_bytes()).hexdigest()}
    report["wall_seconds_before_report_write"] = time.perf_counter()-STARTED
    report["cpu_seconds_before_report_write"] = time.process_time()-CPU_STARTED
    (output / "REPORT.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    receipt = {"report_sha256": hashlib.sha256((output / "REPORT.json").read_bytes()).hexdigest(),
        "wall_seconds_through_report_write": time.perf_counter()-STARTED,
        "cpu_seconds_through_report_write": time.process_time()-CPU_STARTED,
        "passed": report["passed"], "model_calls": 0}
    (output / "RECEIPT.json").write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    print(json.dumps(receipt, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
