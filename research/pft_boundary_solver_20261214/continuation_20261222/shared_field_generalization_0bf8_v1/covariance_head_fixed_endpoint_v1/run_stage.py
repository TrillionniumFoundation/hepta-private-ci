"""One registered stage per process; failures retain all materialized artifacts."""
import argparse
import json
import math
from pathlib import Path
import time
import traceback
from execution_support import (Ledger, digest_file, package_versions,
                               source_contract, write_json)

def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, tuple):
        return [clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return "nonfinite:" + repr(value)
    return value

def artifact_identities(root):
    result = {}
    for path in sorted(Path(root).rglob("*")):
        if path.is_symlink():
            raise ValueError("artifact symlinks are not permitted")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = {
                "bytes": path.stat().st_size, "sha256": digest_file(path)}
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["construct", "evaluate"], required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--construction-dir")
    parser.add_argument("--binding")
    parser.add_argument("--binding-sha256")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    ledger = Ledger(out / "CALLS.jsonl")
    record = {"schema": "pft.fixed_endpoint_covariance_head.result.v1",
              "stage": args.stage, "status": "started", "automatic_retry": False,
              "source_commit": args.source_commit, "protocol_sha256": args.protocol_sha256,
              "partial_kernel_counts_on_exception_are_unknown": True,
              "cost_counter_scope": "Named software operations, not every internal BLAS kernel; complete phase and child wall/CPU include all work."}
    success = False
    try:
        protocol, source = source_contract(args.protocol_sha256, args.source_commit)
        write_json(out / "SOURCE_MANIFEST.json", source)
        record["packages"] = package_versions()
        if args.stage == "construct":
            from build_candidate import run
            run(out, protocol, record, ledger)
        else:
            if not args.construction_dir or not args.binding or not args.binding_sha256:
                raise ValueError("published construction binding is required for evaluation")
            from evaluate_fresh import run
            run(out, protocol, record, ledger, args.construction_dir, args.binding,
                args.binding_sha256, args.source_commit, args.protocol_sha256)
        from build_candidate import finite_tree
        if not finite_tree(record):
            raise ValueError("nonfinite result refused")
        record["status"] = "completed"
        success = True
    except BaseException as error:
        record["status"] = "failed"
        record["partial_kernel_counts_on_exception_are_unknown"] = True
        record["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
    record["ledger"] = ledger.summary()
    record["wall_seconds_before_final_reports"] = time.perf_counter() - started
    record["cpu_seconds_before_final_reports"] = time.process_time() - cpu
    write_json(out / "RESULTS.json", clean(record))
    files = artifact_identities(out)
    required = {"RESULTS.json", "SOURCE_MANIFEST.json", "CALLS.jsonl"}
    if args.stage == "construct":
        required.update({"AQ_HEAD.npz", "FACTORS.npz", "CANDIDATE_IDENTITY.json",
                         "CONSTRUCTION_INPUTS.npz", "NATIVE_SCORES.npz", "ORIGINAL_COSTS.json"})
    else:
        required.update({"BINDING.json", "FRESH_INPUTS.npz", "NATIVE_SCORES.npz",
                         "dataset_cache/validation-00000-of-00001.parquet"})
    delivery = success and required.issubset(files)
    write_json(out / "COMPLETION.json", {
        "schema": "pft.fixed_endpoint_covariance_head.completion.v1",
        "stage": args.stage, "compute_succeeded": success, "delivery_complete": delivery,
        "required_files_present": required.issubset(files), "files": files,
        "source_commit": args.source_commit, "protocol_sha256": args.protocol_sha256,
        "primary_success": record.get("primary_success"),
        "automatic_retry": False, "scientific_stage_attempts": 1,
        "gradient_calls": 0, "optimizer_calls": 0,
        "fresh_evaluation_is_separate_after_actual_candidate_git_commit": True})
    print(json.dumps({"stage": args.stage, "compute_succeeded": success,
                      "delivery_complete": delivery,
                      "construction_gates_passed": record.get("construction_and_native_gates_passed"),
                      "primary_success": record.get("primary_success")}, sort_keys=True), flush=True)
    return 0 if delivery else 1

if __name__ == "__main__":
    raise SystemExit(main())
