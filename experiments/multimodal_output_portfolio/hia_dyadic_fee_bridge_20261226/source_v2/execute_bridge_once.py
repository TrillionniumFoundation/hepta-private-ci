"""One-shot bridge supervisor; actual publication and inherited exact lock required."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import time
import traceback
import zipfile

ENTERED = time.monotonic()
DEADLINE = ENTERED + 360
HERE = Path(__file__).resolve().parent

def checked_manifest(expected):
    raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("supervisor source manifest differs")
    value = json.loads(raw)
    for name, row in value["files"].items():
        path = HERE / name
        if path.is_symlink() or not path.resolve().is_relative_to(HERE) or not path.is_file():
            raise ValueError("unsafe source path")
        data = path.read_bytes()
        if len(data) != row["bytes"] or sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("source bytes differ: " + name)
    return value, raw

def archive_once(output, destination):
    # Complete originals or explicit failure. No omission to fit a transport cap.
    paths = sorted(p for p in output.rglob("*") if p.is_file())
    if any(p.is_symlink() for p in paths):
        raise ValueError("symlink in originals")
    total = sum(p.stat().st_size for p in paths)
    if total > 1500 << 20:
        raise ValueError("raw originals exceed the fixed 1500 MiB bound")
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for path in paths:
            z.write(path, str(path.relative_to(output)))
    with zipfile.ZipFile(destination) as z:
        if z.testzip() is not None or len(z.infolist()) != len(paths):
            raise ValueError("archive CRC or member count differs")
        for path in paths:
            name = str(path.relative_to(output))
            if sha256(z.read(name)).digest() != sha256(path.read_bytes()).digest():
                raise ValueError("archived member differs")
    if destination.stat().st_size > 1536 << 20:
        raise ValueError("full archive exceeds the fixed 1536 MiB transport bound")
    h = sha256()
    with destination.open("rb") as stream:
        while data := stream.read(1 << 20):
            h.update(data)
    return {"path": str(destination), "bytes": destination.stat().st_size,
            "sha256": h.hexdigest(), "members": len(paths), "complete": True}

def main(args):
    manifest_value, source_raw = checked_manifest(args.source_manifest)
    sys.path.insert(0, str(HERE))
    from retention import raw_write, json_write, manifest, failure
    from admission import materialize
    from bridge_execution_contract import (SOURCE_PROFILE, EXPECTED_COUNTS, EXPECTED_EXACT_RECORDS,
        checked_publication, inherited_environment)
    from runtime_job_identity import observe_job, require_same_job
    output = Path(args.output).absolute()
    output.mkdir(parents=False, exist_ok=False)
    errors, original_error = [], None
    process, stdout, stderr = None, None, None
    state = {"schema": "hia.exp-fee-bridge.outer.v2", "profile": SOURCE_PROFILE,
             "commit": args.commit, "publication_sha256": args.publication_sha256,
             "source_manifest_sha256": args.source_manifest,
             "environment_sha256": args.environment_sha256, "status": "NOT_STARTED",
             "deadline_seconds_from_entry": 360, "child_timeout_seconds": 300,
             "retry_count": 0}
    retained_archive = None
    job_before = None
    try:
        job_before = observe_job(os.environ)
        state["runtime_job_before"] = job_before
        json_write(output / "RUNTIME_JOB_BEFORE.json", job_before)
        if len(args.commit) != 40 or any(x not in "0123456789abcdef" for x in args.commit):
            raise ValueError("actual publication commit must be supplied")
        if os.getpriority(os.PRIO_PROCESS, 0) != 15:
            raise ValueError("caller must select nice 15 before this one-shot invocation")
        publication, publication_raw = checked_publication(args.publication,
            args.publication_sha256, args.commit, args.source_manifest, manifest_value["files"])
        lock, environment_use = inherited_environment(args.environment_lock,
            args.environment_sha256, args.source_manifest, job_before)
        state["environment_use"] = environment_use
        state["publication_tree"] = publication["tree"]
        free_bytes = shutil.disk_usage(output).free
        state["disk_free_before_materialization"] = free_bytes
        json_write(output / "INTENT.json", state)
        if free_bytes < 4 << 30:
            raise ValueError("insufficient fixed original-retention disk reserve")
        raw_write(output / "environment.lock.json", Path(args.environment_lock).read_bytes())
        raw_write(output / "PUBLICATION.original.json", publication_raw)
        for name in manifest_value["files"]:
            raw_write(output / "source" / name, (HERE / name).read_bytes())
        raw_write(output / "source" / "SOURCE_MANIFEST.json", source_raw)
        materialized = materialize(args.base_checkout, output / "hepta", HERE,
            args.source_manifest, lock, output / "materialization")
        command = [lock["python"]["executable"], "-I", "-B",
            str(output / "source" / "run_bridge_qualification.py"),
            "--commit", args.commit, "--source-manifest", args.source_manifest,
            "--environment-lock", str(output / "environment.lock.json"),
            "--environment-sha256", args.environment_sha256,
            "--materialization", str(output / "materialization" / "MATERIALIZATION.json"),
            "--hepta-root", str(output / "hepta"), "--output", str(output / "science"),
            "--runtime-job-id", job_before["job_id"],
            "--publication", str(output / "PUBLICATION.original.json"),
            "--publication-sha256", args.publication_sha256]
        env = dict(os.environ)
        env.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
                   OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        json_write(output / "CHILD_INTENT.json", {"argv": command, "new_process_group": True,
                   "deadline_accounting_not_parent_io_preemption": True,
                   "runtime_job_before": job_before, "job_id_not_an_authorization_token": True})
        stdout = (output / "stdout.bin").open("xb", buffering=0)
        stderr = (output / "stderr.bin").open("xb", buffering=0)
        # Preserve the actual supervisor identity; never clear or rewrite HEPTA_*.
        require_same_job(job_before, observe_job(os.environ))
        require_same_job(job_before, observe_job(env))
        # Last gate is after snapshot/log/file I/O. Scheduling is not hard real time.
        remaining = DEADLINE - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("expired before Popen; zero child invocations")
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr,
                                   env=env, start_new_session=True)
        state.update(status="STARTED", pid=process.pid,
                     remaining_at_launch=remaining, launch_attempts=1)
        try:
            returncode = process.wait(timeout=min(300, max(0.001, DEADLINE - time.monotonic())))
        except subprocess.TimeoutExpired:
            state["status"] = "TIMEOUT"
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            returncode = process.wait(timeout=5)
        state["returncode"] = returncode
        if state["status"] != "TIMEOUT":
            state["status"] = "EXITED"
        if returncode != 0 or state["status"] == "TIMEOUT":
            raise ValueError("child did not complete successfully; do not retry")
        science = output / "science"
        result = json.loads((science / "RESULT.json").read_bytes())
        terminal = json.loads((science / "PROCESS.json").read_bytes())
        recorded = json.loads((science / "FILE_MANIFEST.json").read_bytes())
        admission = json.loads((science / "ADMISSION.json").read_bytes())
        if any(value.get("commit") != args.commit
               or value.get("source_manifest_sha256") != args.source_manifest
               or value.get("environment_sha256") != args.environment_sha256
               or value.get("publication_sha256") != args.publication_sha256
               or value.get("profile") != SOURCE_PROFILE
               for value in (result, admission)):
            raise ValueError("inner source, environment or actual publication scope differs")
        for item in (admission.get("runtime_job_before"), result.get("runtime_job_before"),
                     result.get("runtime_job_after"), terminal.get("runtime_job_before"),
                     terminal.get("runtime_job_after")):
            require_same_job(job_before, item)
        if (result.get("passed") is not True or terminal.get("status") != "PASSED"
                or terminal.get("error") is not None or terminal.get("finalization_errors")
                or recorded.get("finalization_errors") or (science / "FAILURE.json").exists()):
            raise ValueError("successful inner result/terminal/originals contract differs")
        expected_actual = {"host_computations_returned": 1, "fresh_proofs_returned": 1,
            "sealed_load_returned": 1, "native_argument_admissions": 28,
            "native_computations_returned": 28, "native_returns_retained": 28,
            "native_comparisons_returned": 28}
        if (result.get("host_case_count") != 50 or result.get("positive_artifacts") != 1
                or result.get("fresh_obligation_count") != 5
                or result.get("fresh_proof_status") != "smt_validated"
                or result.get("native_return_count") != 28
                or len(result.get("native_return_rows", [])) != 28
                or result.get("native_comparison_quantization_divisions") != 112
                or result.get("canonical_emit_api_calls_including_compile") != 2
                or result.get("counts") != EXPECTED_COUNTS
                or terminal.get("counts") != EXPECTED_COUNTS
                or result.get("actual_boundaries") != expected_actual
                or terminal.get("actual_boundaries") != expected_actual
                or result.get("old_35_obligation_matrix_replayed") is not False
                or result.get("old_1152_native_matrix_replayed") is not False
                or result.get("adopted") is not False
                or terminal.get("exact_record_errors")
                or terminal.get("exact_records_attempted") != terminal.get("exact_records_completed")
                or terminal.get("exact_records_completed") != EXPECTED_EXACT_RECORDS):
            raise ValueError("Actual bridge host/proof/native or preservation counts differ")
        host_counts = result["host_actual_counts"]
        expected_host = {"case_invocations": 50, "case_completed": 50,
            "bridge_attempted": 42, "bridge_returned": 28,
            "exp_completed_prefixes": 29, "exp_divisions_returned": 1972,
            "exp_series_steps": 928, "quantization_rows_observed": 119,
            "reference_pairs": 28, "host_return_reference": 28,
            "comparison_quantization_divisions": 112,
            "expected_input_refusals": 12, "expected_fee_refusals": 1,
            "expected_wire_refusals": 4, "injected_retainer_errors": 2,
            "native_calls": 0, "smt_calls": 0, "model_calls": 0, "retention_errors": 0}
        if host_counts != expected_host:
            raise ValueError("Fixed host50 actual boundary ledger differs")
        actual_inventory = set()
        for path in science.rglob("*"):
            if path.is_symlink():
                raise ValueError("Unsafe science original")
            if path.is_file():
                actual_inventory.add(str(path.relative_to(science)))
        if actual_inventory != set(recorded["files"]) | {"FILE_MANIFEST.json"}:
            raise ValueError("Complete science original inventory differs")
        for name, row in recorded["files"].items():
            path = science / name
            if Path(name).is_absolute() or ".." in Path(name).parts or not path.resolve().is_relative_to(science):
                raise ValueError("Unsafe original manifest member")
            data = path.read_bytes()
            if len(data) != row["bytes"] or sha256(data).hexdigest() != row["sha256"]:
                raise ValueError("Science original differs")
        state["inner_passed"] = True
        state["actual_summary"] = {"host_cases": 50, "fresh_obligations": 5,
            "native_returns": 28, "host_actual_counts": host_counts,
            "counts": result["counts"], "actual_boundaries": expected_actual,
            "fresh_proof_subject": result["fresh_proof_subject"]}
    except BaseException as exc:
        original_error = {"type": type(exc).__name__, "message": str(exc),
                          "traceback": traceback.format_exc()}
        state["error"] = original_error
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                state["returncode"] = process.wait(timeout=5)
            except BaseException as exc:
                errors.append({"phase": "child_termination", **failure(exc)})
        for stream, label in ((stdout, "stdout"), (stderr, "stderr")):
            if stream is not None:
                try:
                    os.fsync(stream.fileno())
                    stream.close()
                except BaseException as exc:
                    errors.append({"phase": "stream_" + label, **failure(exc)})
        try:
            job_after = observe_job(os.environ)
            state["runtime_job_after"] = job_after
            json_write(output / "RUNTIME_JOB_AFTER.json", job_after)
            require_same_job(job_before, job_after)
        except BaseException as exc:
            errors.append({"phase": "runtime_job_after", **failure(exc)})
            print(json.dumps(errors[-1]), file=sys.stderr, flush=True)
        state["wall_seconds_before_finalization"] = time.monotonic() - ENTERED
        state["finalization_errors"] = list(errors)
        for label, action in (
            ("execution", lambda: json_write(output / "EXECUTION.json", state)),
            ("manifest", lambda: json_write(output / "FILE_MANIFEST.json", manifest(output, errors)))):
            try:
                action()
            except BaseException as exc:
                errors.append({"phase": label, **failure(exc)})
                print(json.dumps(errors[-1]), file=sys.stderr, flush=True)
        try:
            retained_archive = archive_once(output, output.with_name(output.name + ".original.zip"))
        except BaseException as exc:
            errors.append({"phase": "archive", **failure(exc)})
            print(json.dumps(errors[-1]), file=sys.stderr, flush=True)
        passed = bool(state.get("inner_passed")) and original_error is None and not errors
        receipt = {"passed": passed, "execution": state, "archive": retained_archive,
                   "finalization_errors": list(errors), "retry_count": 0,
                   "total_wall_seconds_before_receipt": time.monotonic() - ENTERED,
                   "production_runtime_modified": False}
        try:
            json_write(output.with_name(output.name + ".receipt.json"), receipt)
        except BaseException as exc:
            errors.append({"phase": "receipt", **failure(exc)})
            print(json.dumps(errors[-1]), file=sys.stderr, flush=True)
        print(json.dumps({"passed": passed and not errors, "output": str(output),
                          "archive": retained_archive, "finalization_errors": errors}), flush=True)
    return 0 if state.get("inner_passed") and original_error is None and not errors else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("commit", "source-manifest", "environment-lock", "environment-sha256",
                "base-checkout", "output", "publication", "publication-sha256"):
        parser.add_argument("--" + key, required=True)
    raise SystemExit(main(parser.parse_args()))
