"""Run exactly the 27 preregistered array workers, sequentially, without models."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import time

from run_registered_arrays import (SOURCE, CASE_LENGTHS, durable_json, sha256_file,
                                   validate_source, validate_manifest)


def validate_successful_result(result: dict, arm: str) -> None:
    """Do not turn success flags on an incomplete child record into a ratio."""
    if not isinstance(result, dict) or result.get("schema") != "pft.matched-readout-arm.v1" or result.get("arm") != arm:
        raise ValueError("successful worker has no matching arm result schema")
    quality = result.get("quality", {})
    for key in ("same_boundary_and_minimum_norm_quality", "numerical_rank_eligible",
                "candidate_available", "algorithm_completed_without_failure"):
        if quality.get(key) is not True:
            raise ValueError("successful worker quality field is missing/false: " + key)
    required_criteria = {"boundary_max_abs_pass", "boundary_relative_frobenius_pass",
        "original_protection_pass", "reference_boundary_max_abs_pass",
        "reference_boundary_relative_frobenius_pass", "reference_original_protection_pass",
        "update_relative_difference_pass", "energy_relative_difference_pass", "objective_gap_pass"}
    criteria = quality.get("criteria", {})
    if set(criteria) != required_criteria or any(value is not True for value in criteria.values()):
        raise ValueError("successful worker does not retain every common quality gate")
    algorithm = result.get("algorithm", {})
    if algorithm.get("failure") is not None or algorithm.get("candidate_available") is not True:
        raise ValueError("successful worker algorithm did not retain a finite candidate")
    for group, keys in (("input_sha256", {"H", "P", "R"}),
                        ("prepared_sha256", {"N", "A"}),
                        ("cache_sha256", {"left", "B", "singular_values"})):
        identity = result.get(group, {})
        if not isinstance(identity, dict) or set(identity) != keys:
            raise ValueError("successful worker has incomplete identity: " + group)
        if any(not isinstance(value, str) or len(value) != 64 or
               any(c not in "0123456789abcdef" for c in value) for value in identity.values()):
            raise ValueError("successful worker has invalid digest: " + group)
    costs = result.get("costs", {})
    phases = ("backend_initialization", "common_P_nullspace_setup", "target_SVD_used_by_optimizer",
              "optimizer_and_reconstruction", "target_SVD_only_for_comparison_validation",
              "common_numerical_validation", "conditional_solve", "array_computation_including_comparison_validation")
    for phase in phases:
        for clock in ("wall_seconds", "cpu_seconds"):
            value = costs.get(phase, {}).get(clock)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"successful worker has missing/nonfinite/negative cost: {phase}/{clock}")
    for clock in ("wall_seconds", "cpu_seconds"):
        conditional = sum(costs[key][clock] for key in phases[1:4])
        total = sum(costs[key][clock] for key in phases[:6])
        if not math.isclose(costs["conditional_solve"][clock], conditional, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("conditional cost does not include all registered solve phases")
        if not math.isclose(costs["array_computation_including_comparison_validation"][clock], total,
                            rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("array cost does not include backend and validation phases")
    if result.get("full_pipeline_cost_complete") is not False or result.get("full_pipeline_speedup") is not None:
        raise ValueError("conditional worker cannot claim a complete pipeline speedup")


def summarize(records: list[dict]) -> dict:
    by_key, rejected = {}, []
    for record in records:
        key = (record.get("case_id"), record.get("arm"), record.get("repetition"))
        if key in by_key:
            rejected.append({"key": list(key), "error": "duplicate worker identity"})
            continue
        by_key[key] = record
        if (record.get("scientific_success") is True and record.get("worker_complete") is True
                and record.get("returncode") == 0):
            try:
                validate_successful_result(record.get("worker_result", {}).get("result"), record.get("arm"))
            except Exception as exc:
                rejected.append({"key": list(key), "error": f"{type(exc).__name__}: {exc}"})
    rejected_keys = {tuple(item["key"]) for item in rejected}
    comparisons = []
    for case_id in CASE_LENGTHS:
        for comparator in ("lbfgs_shared_svd", "lbfgs_native"):
            selected = [by_key.get((case_id, arm, repetition))
                        for repetition in range(3) for arm in ("svd", comparator)]
            ready = all(record is not None and record.get("scientific_success") is True
                        and record.get("worker_complete") is True and record.get("returncode") == 0
                        and (record["case_id"], record["arm"], record["repetition"]) not in rejected_keys
                        for record in selected)
            identities = []
            if ready:
                for record in selected:
                    result = record["worker_result"]["result"]
                    identities.append((result["input_sha256"], result["prepared_sha256"], result["cache_sha256"]))
                ready = all(value == identities[0] for value in identities)
            item = {"case_id": case_id, "comparator": comparator,
                    "primary": comparator == "lbfgs_shared_svd",
                    "all_three_repetitions_matched": bool(ready),
                    "ratio_definition": "median comparator conditional cost / median SVD conditional cost",
                    "conditional_wall_ratio": None, "conditional_cpu_ratio": None,
                    "full_pipeline_speedup": None}
            if ready:
                for clock, label in (("wall_seconds", "conditional_wall_ratio"),
                                     ("cpu_seconds", "conditional_cpu_ratio")):
                    medians = {}
                    for arm in ("svd", comparator):
                        medians[arm] = statistics.median(
                            by_key[(case_id, arm, rep)]["worker_result"]["result"]["costs"]["conditional_solve"][clock]
                            for rep in range(3))
                    ratio = medians[comparator] / medians["svd"] if medians["svd"] > 0 else None
                    item[label] = ratio if ratio is not None and math.isfinite(ratio) else None
                    item[f"median_{clock}"] = medians
            comparisons.append(item)
    return {"comparisons": comparisons, "rejected_successful_worker_records": rejected,
            "all_primary_pairs_matched": all(c["all_three_repetitions_matched"] for c in comparisons if c["primary"]),
            "full_pipeline_speedup": None,
            "inference_scope": "Descriptive fixed finite array comparison only; no complete model-training speed inference."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--input-manifest", required=True, type=Path)
    parser.add_argument("--input-manifest-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    registration = validate_source(SOURCE, args.source_commit)
    validate_manifest(args.input_manifest, args.input_manifest_sha256, registration)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    orders = registration["protocol"]["execution_plan"]["order_by_repetition"]
    timeout = registration["protocol"]["execution_plan"]["worker_wall_limit_seconds"]
    plan = [{"case_id": case_id, "repetition": repetition, "arm": arm}
            for case_id in CASE_LENGTHS for repetition, order in enumerate(orders) for arm in order]
    if len(plan) != 27:
        raise ValueError("registered plan must contain exactly 27 workers")
    durable_json(output / "RUN_PLAN.json", {
        "schema": "pft.matched-readout-run-plan.v1", "source_commit": args.source_commit,
        "source_freeze_sha256": registration["freeze_sha256"],
        "input_manifest_sha256": args.input_manifest_sha256, "plan": plan,
        "actual_array_reads_before_plan_commit": 0, "worker_wall_limit_seconds": timeout,
    })
    records, integrity_errors = [], []
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    study = {"schema": "pft.matched-readout-study.v1", "complete": False,
             "source_commit": args.source_commit, "source_freeze_sha256": registration["freeze_sha256"],
             "input_manifest_sha256": args.input_manifest_sha256, "actual_model_calls": 0,
             "planned_workers": 27, "records": records, "integrity_errors": integrity_errors}
    fatal = None
    try:
        for item in plan:
            label = f"{item['case_id']}_{item['arm']}_r{item['repetition']}"
            worker_output = output / label
            command = [sys.executable, str(SOURCE / "run_registered_arrays.py"),
                       "--source-commit", args.source_commit,
                       "--input-manifest", str(args.input_manifest.resolve()),
                       "--input-manifest-sha256", args.input_manifest_sha256,
                       "--case", item["case_id"], "--arm", item["arm"],
                       "--repetition", str(item["repetition"]), "--output", str(worker_output)]
            record = {**item, "command": command, "returncode": None,
                      "worker_complete": False, "scientific_success": False,
                      "failure": None}
            start = time.perf_counter()
            before_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
            try:
                with (output / f"{label}.stdout.log").open("wb") as stdout, (output / f"{label}.stderr.log").open("wb") as stderr:
                    result = subprocess.run(command, stdout=stdout, stderr=stderr,
                                            timeout=timeout, check=False,
                                            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
                record["returncode"] = result.returncode
            except subprocess.TimeoutExpired:
                record["failure"] = "registered_worker_wall_limit_exceeded; worker killed; no retry"
            after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
            record["fresh_worker_wall_seconds"] = time.perf_counter() - start
            record["fresh_worker_cpu_seconds"] = (after_cpu.ru_utime + after_cpu.ru_stime
                                                  - before_cpu.ru_utime - before_cpu.ru_stime)
            result_path = worker_output / "RESULTS.json"
            if result_path.exists():
                try:
                    record["worker_result_sha256"] = sha256_file(result_path)
                    def reject_nonfinite_constant(value: str) -> None:
                        raise ValueError("nonfinite JSON constant: " + value)
                    worker = json.loads(result_path.read_text(), parse_constant=reject_nonfinite_constant)
                    if worker.get("schema") != "pft.matched-readout-worker.v1" or worker.get("source_commit") != args.source_commit:
                        raise ValueError("worker schema/source commit differs from run plan")
                    if any(worker.get(key) != item[key] for key in ("case_id", "arm", "repetition")):
                        raise ValueError("worker identity differs from run plan")
                    if worker.get("source_freeze_sha256") != registration["freeze_sha256"] or worker.get("input_manifest_sha256") != args.input_manifest_sha256:
                        raise ValueError("worker source/input identity differs from run plan")
                    if type(worker.get("complete")) is not bool or type(worker.get("scientific_success")) is not bool:
                        raise ValueError("worker completion/success fields must be Boolean")
                    if worker["scientific_success"]:
                        if (not worker["complete"] or record["returncode"] != 0 or worker.get("failure") is not None
                                or worker.get("integrity_errors") != []):
                            raise ValueError("worker success contradicts its completion/exit/integrity state")
                        validate_successful_result(worker.get("result"), item["arm"])
                    record["worker_result"] = worker
                    record["worker_complete"] = bool(worker.get("complete"))
                    record["scientific_success"] = bool(worker.get("scientific_success"))
                except Exception as exc:
                    message = f"unusable_worker_result: {type(exc).__name__}: {exc}"
                    record["failure"] = (record["failure"] + "; " + message) if record["failure"] else message
            else:
                record["failure"] = record["failure"] or "worker_result_missing"
            records.append(record)
            durable_json(output / f"{label}.receipt.json", record)
            # A changed source/manifest is an integrity failure, not another valid arm.
            validate_source(SOURCE, args.source_commit)
            validate_manifest(args.input_manifest, args.input_manifest_sha256, registration)
            study["summary"] = summarize(records)
            durable_json(output / "STUDY_RESULTS.json", study)
        study["complete"] = len(records) == 27 and all(
            r["worker_complete"] and r["returncode"] in (0, 2) and r["failure"] is None for r in records)
    except BaseException as exc:
        fatal = exc
        study["failure"] = f"{type(exc).__name__}: {exc}"
        study["complete"] = False
    finally:
        for label, check in (
            ("source_after", lambda: validate_source(SOURCE, args.source_commit)),
            ("manifest_after", lambda: validate_manifest(args.input_manifest, args.input_manifest_sha256, registration)),
        ):
            try:
                check()
            except BaseException as exc:
                integrity_errors.append(f"{label}: {type(exc).__name__}: {exc}")
        if integrity_errors:
            study["complete"] = False
        try:
            study["summary"] = summarize(records)
        except BaseException as exc:
            integrity_errors.append(f"final_summary: {type(exc).__name__}: {exc}")
            study["complete"] = False
            study["summary"] = {"comparisons": [], "all_primary_pairs_matched": False,
                                 "full_pipeline_speedup": None, "summary_error": repr(exc)}
        study["summary"]["entire_registered_execution_complete"] = study["complete"]
        if not study["complete"]:
            study["summary"]["all_primary_pairs_matched"] = False
            for comparison in study["summary"]["comparisons"]:
                comparison["all_three_repetitions_matched"] = False
                comparison["conditional_wall_ratio"] = None
                comparison["conditional_cpu_ratio"] = None
                comparison["withheld_reason"] = "entire registered study incomplete or integrity failure"
        study["launcher_elapsed_after_initial_preflight"] = {
            "wall_seconds": time.perf_counter() - wall_start,
            "parent_cpu_seconds": time.process_time() - cpu_start,
            "fresh_worker_cpu_seconds_sum": sum(r.get("fresh_worker_cpu_seconds", 0.0) for r in records),
        }
        study["unrun_plan_entries"] = plan[len(records):]
        durable_json(output / "STUDY_RESULTS.json", study)
    if fatal is not None:
        raise fatal
    if integrity_errors:
        raise RuntimeError("study integrity checks failed")
    if not study["complete"] or not study["summary"]["all_primary_pairs_matched"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
