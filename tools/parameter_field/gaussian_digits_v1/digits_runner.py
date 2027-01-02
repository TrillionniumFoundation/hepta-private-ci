"""Prepare immutable inputs, select on validation, then evaluate test once."""
import time
ENTRY_WALL = time.perf_counter()
import os
import sys
sys.dont_write_bytecode = True
for _thread_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                         "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_thread_variable] = "1"

import argparse
from datetime import datetime, timezone
from pathlib import Path
import re
import resource
import traceback
from digits_io import (Budget, PROTOCOL_SHA256, RUNNER_FILES, checked_run_path,
                       identity, load_field_module, read_json, require_identity,
                       source_file, verify_prepared, verify_versions,
                       write_bytes, write_json)


def process_cost():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"wall_seconds_from_runner_entry": time.perf_counter() - ENTRY_WALL,
            "process_cpu_seconds": time.process_time(),
            "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
            "peak_rss_bytes": usage.ru_maxrss * 1024,
            "scope": "wall from first runner statement; CPU includes interpreter startup; receipt write/exit excluded"}


def command_record():
    return {"original_argv": sys.orig_argv, "resolved_python_executable": sys.executable,
            "working_directory": str(Path.cwd())}


def prepare(args):
    run = checked_run_path(args.output)
    if run.exists():
        raise FileExistsError("prepare requires a new run directory")
    protocol_path, split_path = Path(args.protocol), Path(args.split)
    if identity(protocol_path)["sha256"] != PROTOCOL_SHA256:
        raise ValueError("protocol differs from preregistered bytes")
    protocol = read_json(protocol_path)
    actual_versions = verify_versions(protocol)
    if identity(split_path)["sha256"] != protocol["dataset"]["split_manifest_sha256"]:
        raise ValueError("split differs from frozen protocol")
    if identity(args.field_module)["sha256"] != protocol["field_source"]["sha256"]:
        raise ValueError("field module differs from frozen source")
    if not re.fullmatch("[0-9a-f]{40}", args.runner_commit):
        raise ValueError("runner commit must be a full lowercase Git SHA")
    bundled_source = source_file()
    require_identity(bundled_source, protocol["dataset"])
    here = Path(__file__).resolve().parent
    inputs = {"protocol.json": protocol_path, "split.json": split_path,
              "digits_source.csv.gz": bundled_source,
              "sources/gaussian_decoupling_field.py": Path(args.field_module),
              **{"sources/" + name: here / name for name in RUNNER_FILES}}
    payloads = {relative: path.read_bytes() for relative, path in inputs.items()}
    run.mkdir(parents=True)
    (run / "sources").mkdir()
    files = {relative: write_bytes(run / relative, raw) for relative, raw in payloads.items()}
    receipt = {"schema": "hepta.gaussian-field.digits.prepared.v1", "status": "prepared",
        "prepared_at_utc": datetime.now(timezone.utc).isoformat(), "command": command_record(),
        "output_directory": str(run), "files": files, "versions": actual_versions,
        "runner_commit": args.runner_commit, "runner_commit_verification": "declared by freezing operator; no network lookup inside runner",
        "field_source": protocol["field_source"], "labels_parsed": 0, "model_fits": 0,
        "test_evaluations": 0, "dataset_operation": "raw byte identity check and copy only",
        "source_provenance_note": "split.source_script_sha256 retains original label-blind preparation identity; current serializer is externally receipted",
        "process_cost_before_receipt": process_cost()}
    prepared_identity = write_json(run / "PREPARED.json", receipt)
    print({"status": "prepared", "run_directory": str(run), "prepared": prepared_identity,
           "labels_parsed": 0, "fits": 0, "test_evaluations": 0}, flush=True)


def execute_stage(args):
    run = checked_run_path(args.run_dir)
    prepared, protocol, split = verify_prepared(run)
    training = args.stage == "train_validate"
    stem = "TRAIN" if training else "TEST"
    if (run / (stem + "_STARTED.json")).exists():
        raise FileExistsError(f"{stem} already started; immutable stages cannot be repeated")
    budget = Budget(protocol)
    try:
        field_module = load_field_module(run / "sources/gaussian_decoupling_field.py")
        if training:
            write_json(run / "TRAIN_STARTED.json", {
                "schema": "hepta.gaussian-field.digits.train-start.v1", "command": command_record(),
                "prepared_receipt": identity(run / "PREPARED.json"), "test_labels_parsed_before_marker": 0})
            from digits_train import train_validate
            result = train_validate(run, prepared, protocol, split, field_module, budget)
        else:
            from digits_evaluate import evaluate_test
            result = evaluate_test(run, protocol, split, field_module, budget,
                                  args.expected_candidate_sha256, args.expected_protocol_sha256, command_record())
        result.update(command=command_record(), run_directory=str(run),
                      resource_budget=budget.snapshot(), whole_process_cost_before_result=process_cost())
        result_identity = write_json(run / (stem + "_RESULT.json"), result)
        write_json(run / (stem + "_PROCESS_RECEIPT.json"), {
            "stage_result": result_identity, "process_cost": process_cost(),
            "provider_money_cost": None, "physical_network_bytes": None,
            "scope_excludes": "operator orchestration, GitHub/source preparation, other subprocesses, receipt write and process exit"})
        print({"stage": args.stage, "status": "complete", "result": result_identity,
               "candidate_manifest": result.get("candidate_manifest")}, flush=True)
    except Exception as error:
        failure = {"status": "failed", "stage": args.stage, "error_type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "command": command_record(),
            "process_cost": process_cost(), "resource_budget": budget.snapshot(),
            "partial_artifacts_retained": True, "test_labels_may_have_been_accessed": not training and (run / "TEST_STARTED.json").exists()}
        failure_path = run / (stem + "_FAILURE.json")
        if not failure_path.exists():
            write_json(failure_path, failure)
        raise
    finally:
        budget.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="stage", required=True)
    prepare_parser = subparsers.add_parser("prepare", help="copy pinned raw inputs and source, without decoding any labels")
    for name in ("protocol", "split", "field-module", "runner-commit", "output"):
        prepare_parser.add_argument("--" + name, required=True)
    train_parser = subparsers.add_parser("train_validate", help="one preregistered train/validation selection pass")
    train_parser.add_argument("--run-dir", required=True)
    test_parser = subparsers.add_parser("evaluate_test", help="single evaluation of explicitly frozen candidates")
    test_parser.add_argument("--run-dir", required=True)
    test_parser.add_argument("--expected-candidate-sha256", required=True)
    test_parser.add_argument("--expected-protocol-sha256", required=True)
    args = parser.parse_args()
    if args.stage == "prepare":
        prepare(args)
    else:
        execute_stage(args)


if __name__ == "__main__":
    main()
