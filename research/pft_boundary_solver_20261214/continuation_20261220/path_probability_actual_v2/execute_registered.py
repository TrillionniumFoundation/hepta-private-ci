"""Execute one frozen case; preserve logs and receipt without retries or scheduling."""
import argparse
import datetime
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

import registration


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest_info(path):
    return {"bytes": path.stat().st_size, "sha256": registration.digest(path)}


def file_bytes(paths, output):
    size = sum(path.stat().st_size for path in paths if path.is_file())
    if output.exists():
        size += sum(path.stat().st_size for path in output.rglob("*") if path.is_file())
    return size


def stop_owned_process(process, graceful_seconds):
    """Only the fresh process group created by this invocation can be signalled."""
    if process.poll() is not None:
        return
    if graceful_seconds > 0:
        try:
            os.killpg(process.pid, signal.SIGINT)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=graceful_seconds)
            return
        except subprocess.TimeoutExpired:
            pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def supervise(argv, env, stdout_path, stderr_path, claim_files, output, limits, on_spawn):
    process = None
    started = time.monotonic()
    record = {"timed_out": False, "output_budget_stop": False, "controller_error": None,
              "timeout_seconds": limits["whole_process_seconds"], "termination_sent": None}
    try:
        with stdout_path.open("x") as stdout, stderr_path.open("x") as stderr:
            process = subprocess.Popen(argv, env=env, stdout=stdout, stderr=stderr, start_new_session=True)
            record.update(pid=process.pid, process_group=process.pid)
            on_spawn(process.pid)
            while process.poll() is None:
                remaining = limits["whole_process_seconds"] - (time.monotonic() - started)
                if remaining <= 0:
                    record.update(timed_out=True, termination_sent="SIGKILL_at_registered_hard_deadline")
                    stop_owned_process(process, 0)
                    break
                if file_bytes([stdout_path, stderr_path, *claim_files], output) > limits["new_output_bytes"]:
                    record.update(output_budget_stop=True, termination_sent="SIGINT_then_bounded_SIGKILL_for_output_budget")
                    stop_owned_process(process, min(limits["shutdown_grace_seconds"], remaining))
                    break
                try:
                    process.wait(timeout=min(1., remaining))
                except subprocess.TimeoutExpired:
                    pass
    except BaseException as error:
        record["controller_error"] = repr(error)
        if process is not None and process.poll() is None:
            remaining = max(0., limits["whole_process_seconds"] - (time.monotonic() - started))
            record["termination_sent"] = "SIGINT_then_bounded_SIGKILL_for_controller_error"
            stop_owned_process(process, min(limits["shutdown_grace_seconds"], remaining))
    finally:
        if process is not None and process.poll() is None:
            stop_owned_process(process, 0)
        record["returncode"] = process.returncode if process is not None else None
        record["wall_seconds"] = time.monotonic() - started
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--case-id", required=True, choices=registration.CASE_IDS)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    if not args.check_only and args.output is None:
        parser.error("--output is required for execution")
    source, model = Path(__file__).resolve().parent, args.model.resolve()
    spec = importlib.util.spec_from_file_location("frozen_path_actual_runner", source / "run_model_experiment.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    runner.check_source_commit(args.source_commit)
    preflight_started = time.monotonic()
    protocol, freeze, freeze_sha = runner.preflight(source, model)
    preflight_seconds = time.monotonic() - preflight_started
    if args.check_only:
        print(json.dumps({"registered_bytes_verified": True, "case_id": args.case_id,
                          "source_commit": args.source_commit, "source_freeze_sha256": freeze_sha,
                          "actual_npz_reads": 0, "actual_model_runs": 0}), flush=True)
        return 0
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    claim = output.parent / (output.name + ".run_claim.json")
    spawn_record = output.parent / (output.name + ".process_started.json")
    stdout_path = output.parent / (output.name + ".stdout.log")
    stderr_path = output.parent / (output.name + ".stderr.log")
    if output.exists() or any(path.exists() for path in (claim, spawn_record, stdout_path, stderr_path)):
        raise ValueError("this registered attempt already has evidence; inspect it instead of replaying")
    argv = [sys.executable, "-u", "-B", str(source / "run_model_experiment.py"),
            "--model", str(model), "--output", str(output), "--case-id", args.case_id,
            "--source-commit", args.source_commit]
    started_utc, started = utc_now(), time.monotonic()
    registration.write_json(claim, {"schema": "pft.path-probability-actual-run-claim.v1",
        "source_commit": args.source_commit, "source_freeze_sha256": freeze_sha, "case_id": args.case_id,
        "started_utc": started_utc, "argv": argv, "automatic_retries": 0})
    environment = os.environ.copy()
    environment.update(protocol["environment_overrides"])
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    def on_spawn(pid):
        registration.write_json(spawn_record, {"pid": pid, "process_group": pid, "created_utc": utc_now(),
            "case_id": args.case_id, "source_freeze_sha256": freeze_sha,
            "meaning": "identity of this controller's one child, not evidence of model completion"})
    before_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    process_receipt = supervise(argv, environment, stdout_path, stderr_path, [claim, spawn_record],
                                output, protocol["resource_limit"], on_spawn)
    after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    output.mkdir(exist_ok=True)
    errors, terminal = [], None
    terminal_path = output / "RESULTS.json"
    if terminal_path.is_file():
        try:
            terminal = json.loads(terminal_path.read_text())
            for key, expected in [("source_commit", args.source_commit), ("source_freeze_sha256", freeze_sha),
                                  ("case_id", args.case_id), ("protocol", protocol["id"])]:
                if terminal.get(key) != expected:
                    errors.append("terminal identity differs: " + key)
        except Exception as error:
            errors.append("terminal result could not be read: " + repr(error))
    else:
        errors.append("no terminal RESULTS.json; model state restoration is unverified")
    hashes_started = time.monotonic()
    try:
        runner.preflight(source, model)
        if registration.digest(source / "SOURCE_FREEZE.json") != freeze_sha:
            raise ValueError("source freeze changed")
        final_bindings_verified = True
    except Exception as error:
        final_bindings_verified = False
        errors.append("final source/input/model hashes: " + repr(error))
    receipt = {"schema": "pft.path-probability-actual-execution.v1", "source_commit": args.source_commit,
               "source_freeze_sha256": freeze_sha, "case_id": args.case_id, "protocol": protocol["id"],
               "argv": argv, "started_utc": started_utc, "finished_utc": utc_now(), **process_receipt,
               "controller_wall_seconds": time.monotonic() - started, "controller_preflight_seconds": preflight_seconds,
               "controller_final_hash_seconds": time.monotonic() - hashes_started,
               "child_user_cpu_seconds": after_cpu.ru_utime - before_cpu.ru_utime,
               "child_system_cpu_seconds": after_cpu.ru_stime - before_cpu.ru_stime,
               "child_max_rss_kib": after_cpu.ru_maxrss, "environment_overrides": protocol["environment_overrides"],
               "source_input_model_bindings_verified_after_process": final_bindings_verified,
               "logs": {path.name: digest_info(path) for path in (stdout_path, stderr_path) if path.is_file()},
               "claim": digest_info(claim), "process_started": digest_info(spawn_record) if spawn_record.is_file() else None,
               "terminal_result": digest_info(terminal_path) if terminal_path.is_file() else None,
               "errors": errors, "automatic_retries": 0, "complete": False, "scientific_success": False,
               "publication_verification_is_the_root_controllers_responsibility": True}
    receipt["complete"] = bool(terminal is not None and terminal.get("complete") is True and not errors
                               and process_receipt["returncode"] == 0 and not process_receipt["timed_out"]
                               and not process_receipt["output_budget_stop"] and process_receipt["controller_error"] is None)
    receipt["scientific_success"] = bool(receipt["complete"] and terminal.get("scientific_success") is True)
    receipt["new_output_bytes_before_receipt"] = file_bytes([claim, spawn_record, stdout_path, stderr_path], output)
    receipt["output_size_within_budget"] = receipt["new_output_bytes_before_receipt"] + len(json.dumps(receipt).encode()) * 2 + 4096 <= protocol["resource_limit"]["new_output_bytes"]
    if not receipt["output_size_within_budget"]:
        receipt["complete"] = receipt["scientific_success"] = False
        errors.append("registered aggregate output budget exceeded including logs and receipt")
    registration.write_json(output / "EXECUTION_RECEIPT.json", receipt)
    print(json.dumps({"case_id": args.case_id, "complete": receipt["complete"],
                      "scientific_success": receipt["scientific_success"], "returncode": receipt["returncode"],
                      "timed_out": receipt["timed_out"], "output": str(output)}), flush=True)
    return 0 if receipt["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
