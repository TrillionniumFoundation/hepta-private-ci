#!/usr/bin/env python3
"""Diagnose fixed original Direct targets using only saved candidate features.

No body forward/JVP/VJP, regression solve, new candidate or adaptive target.
The fixed-head output gradient is computed explicitly for the error bound.
Run only after the root has recovered actual immutable comparison artifacts.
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

from audit_direct_common import Audit, prediction_arrays
from audit_realization_math import FixedHead

TAUS = [-1.0, -.5, -.25, -.125, 1.0, .5, .25, .125]


def round_records(audit, execution, number, parameters, head, example_rows):
    directory = execution / "direct_search" / f"round_{number:02}"
    name = f"round{number:02}"
    result = {"round": number, "availability": "started", "candidates": []}
    samples, labels, features, logits, losses = prediction_arrays(audit.csv(directory / "BASELINE.csv"))
    expected_samples = (37*(32*number+np.arange(32))+17) % 1000
    if len(samples) != 32:
        raise ValueError("baseline batch is incomplete")
    if not audit.check(name+"/registered_sample_order", np.array_equal(samples, expected_samples)):
        raise ValueError("baseline samples differ from the registered order")
    target_file = audit.json(directory / "direct" / "TARGETS.json")
    native_direct = audit.json(directory / "direct" / "DIRECT_SUMMARY.json")
    selection = audit.json(directory / "SELECTION.json")
    records = target_file["examples"]
    complete_target = len(records) == 32 and all(row.get("stage") == "complete" for row in records)
    result.update(native_usable=native_direct["usable"], original_target_complete=complete_target,
        original_target_policy="The saved proposal target is fixed before any candidate; tau never redefines t")
    target = None
    if complete_target:
        if not audit.check(name+"/target_order_labels", all(row["position"] == i and row["label"] == int(labels[i])
                    for i, row in enumerate(records))):
            raise ValueError("complete targets do not align with baseline examples")
        target = head.prepare(name, features, labels, logits, losses, records)
        result["target_diagnostics"] = {"minimum_beta": float(target["beta"].min()),
            "maximum_beta": float(target["beta"].max()), "zero_beta_examples": int(np.sum(target["beta"] == 0)),
            "mean_stored_target_drop": float(target["target_drop"].mean()),
            "nonpositive_stored_target_drop_examples": int(np.sum(target["target_drop"] <= 0)),
            "maximum_association_error": float(target["target_association_error_linf"].max())}
    else:
        result["target_diagnostics"] = None
        result["target_unavailable_reason"] = "original_target_records_incomplete"
    for index, tau in enumerate(TAUS):
        candidate = {"index": index, "tau": tau, "bound_diagnostics": None}
        result["candidates"].append(candidate)
        child = directory / f"candidate_{index}"
        prefix = name+f"/candidate{index}"
        try:
            record = audit.json(child / "CANDIDATE.json")
            candidate["native_status"] = record.get("status")
            audit.check(prefix+"/registered_probe", record.get("index") == index and record.get("tau") == tau)
            if record.get("status") in ("illegal_installation", "not_attempted_unusable_direction"):
                candidate["unavailable_reason"] = record["status"]
                candidate["native_reason"] = record.get("reason")
                audit.check(prefix+"/no_unperformed_feature_claim", record.get("evaluated") is False
                            and not (child / "PREDICTIONS.csv").exists())
                continue
            if record.get("status") != "evaluated" or record.get("evaluated") is not True:
                candidate["unavailable_reason"] = "unfinished_candidate_evaluation"
                audit.check(prefix+"/complete_candidate_record", False)
                continue
            candidate["native_acceptable"] = record.get("acceptable")
            candidate["native_selected"] = selection.get("selected_index") == index
            if target is None:
                candidate["unavailable_reason"] = "evaluated_candidate_without_complete_original_target"
                audit.check(prefix+"/target_available_for_evaluated_candidate", False)
                continue
            actual_parameters = audit.parameters(child / "PARAMETERS.f64le")
            if not audit.check(prefix+"/fixed_head_bits", np.array_equal(
                    actual_parameters[76:].view(np.uint64), parameters[76:].view(np.uint64))):
                candidate["unavailable_reason"] = "head_changed"
                continue
            c_samples, c_labels, c_features, c_logits, c_losses = prediction_arrays(audit.csv(child / "PREDICTIONS.csv"))
            if not audit.check(prefix+"/complete_aligned_batch", len(c_samples) == 32
                    and np.array_equal(c_samples, samples) and np.array_equal(c_labels, labels)):
                candidate["unavailable_reason"] = "incomplete_or_misaligned_candidate_batch"
                continue
            rows, batch = head.candidate(prefix, target, c_features, c_logits, c_losses, c_samples)
            for row in rows:
                row.update(round=number, candidate_index=index, coefficient_tau=tau,
                           native_acceptable=record.get("acceptable"), native_selected=candidate["native_selected"])
            example_rows.extend(rows)
            candidate["bound_diagnostics"] = batch
            candidate["unavailable_reason"] = None
        except Exception as error:
            candidate["unavailable_reason"] = "missing_or_invalid_evidence"
            candidate["error"] = {"type": type(error).__name__, "message": str(error)}
            audit.check(prefix+"/available_evidence", False, candidate["error"])
    result["availability"] = "processed"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    execution, output = args.execution.resolve(), args.output.resolve()
    if not execution.is_dir() or output.exists() or output == execution or execution in output.parents:
        raise ValueError("execution must exist; output must be new and outside it")
    output.mkdir(parents=True, exist_ok=False)
    audit = Audit(execution)
    report = {"schema": "hepta.reflected-comparison.saved-realization-bound.v1", "complete": False,
        "rounds": [], "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()},
        "scope": "Finite-precision diagnostics for fixed original stored targets; no interval proof or new model evaluation",
        "condition_failure_is_not_CE_failure": True,
        "timing_scope": "From immediately after importing time, including later imports, argument parsing, reads and output writing; excludes interpreter startup and final receipt write",
        "ratio_null_semantics": "Zero/nonpositive denominator, nonpositive target budget, degenerate head, or numerical overflow; never imputed zero",
        "beta_diagnostic_scope": "Normalized quantities at each saved beta; no counterfactual beta sweep or causal beta comparison",
        "target_policy": "No candidate-specific adjustment of t, beta or target; no development data is read"}
    example_rows = []
    try:
        for name in (Path(__file__).name, "audit_realization_math.py", "audit_direct_common.py",
                     "DIRECT_REALIZATION_BOUND.md", "AUDIT_REALIZATION.md"):
            audit.read(Path(__file__).with_name(name))
        parameters = audit.parameters(execution / "direct_search" / "INITIAL.f64le")
        head = FixedHead(audit, parameters)
        report["head_constants"] = {"S_l2": head.s_l2, "S_linf": head.s_linf,
            "label_diameters_l2": head.pair_l2.max(axis=1).tolist(),
            "label_diameters_linf": head.pair_l1.max(axis=1).tolist()}
        for number in range(24):
            try:
                report["rounds"].append(round_records(audit, execution, number, parameters, head, example_rows))
            except Exception as error:
                detail = {"type": type(error).__name__, "message": str(error)}
                report["rounds"].append({"round": number, "availability": "missing_or_invalid", "error": detail})
                audit.check(f"round{number:02}/available_evidence", False, detail)
        native = audit.json(execution / "direct_search" / "SUMMARY.json")
        audit.check("native_arm_completed", native.get("complete") is True and native.get("status") == "completed")
        allowed_unavailable = (None, "illegal_installation", "not_attempted_unusable_direction")
        report["complete"] = all(row["availability"] == "processed"
            and all(candidate.get("unavailable_reason") in allowed_unavailable for candidate in row["candidates"])
            for row in report["rounds"])
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error)}
        audit.check("analysis_exception", False, report["failure"])
    try:
        audit.unchanged_inputs()
    except BaseException as error:
        report["complete"] = False
        audit.check("input_integrity", False, {"type": type(error).__name__, "message": str(error)})
    batches = [candidate["bound_diagnostics"] for row in report["rounds"] for candidate in row.get("candidates", [])
               if candidate.get("bound_diagnostics") is not None]
    report["evaluated_candidates_with_available_bounds"] = len(batches)
    report["computed_batch_conditions_holding"] = sum(row["computed_CE_gate_sufficient"] for row in batches)
    report["batch_condition_fails_but_actual_CE_decreases"] = sum(not row["computed_CE_gate_sufficient"]
        and row["actual_mean_head_CE_change"] < 0 for row in batches)
    report["checks"] = len(audit.checks)
    report["consistency_failures"] = sum(not item["passed"] for item in audit.checks)
    report["consistency_passed"] = report["complete"] and report["consistency_failures"] == 0
    report["operations"], report["inputs"] = audit.operations, audit.inputs
    for filename, rows in (("EXAMPLE_DIAGNOSTICS.jsonl.gz", example_rows), ("CHECKS.jsonl.gz", audit.checks)):
        path = output / filename
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, allow_nan=False)+"\n")
        report[filename] = {"rows": len(rows), "bytes": path.stat().st_size,
                           "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    report["wall_seconds_before_report_write"] = time.perf_counter()-STARTED
    report["cpu_seconds_before_report_write"] = time.process_time()-CPU_STARTED
    report_path = output / "REPORT.json"
    report_path.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    receipt = {"report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
        "wall_seconds_through_report_write": time.perf_counter()-STARTED,
        "cpu_seconds_through_report_write": time.process_time()-CPU_STARTED,
        "consistency_passed": report["consistency_passed"], "model_calls": 0,
        "timing_scope": report["timing_scope"]}
    (output / "RECEIPT.json").write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    print(json.dumps(receipt, sort_keys=True))
    return 0 if report["consistency_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
