"""Actual one-shot supervisor candidate. A reviewed environment lock is mandatory."""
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
    from admission import runtime_identity, materialize
    from runtime_job_identity import observe_job, require_same_job
    output = Path(args.output).absolute()
    output.mkdir(parents=False, exist_ok=False)
    errors, original_error = [], None
    process, stdout, stderr = None, None, None
    state = {"schema": "hia.isolated-shr.outer.v1", "commit": args.commit,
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
        lock = runtime_identity(args.environment_lock, args.environment_sha256,
                                args.source_manifest, expected_job=job_before)
        free_bytes = shutil.disk_usage(output).free
        state["disk_free_before_materialization"] = free_bytes
        json_write(output / "INTENT.json", state)
        if free_bytes < 4 << 30:
            raise ValueError("insufficient fixed original-retention disk reserve")
        raw_write(output / "environment.lock.json", Path(args.environment_lock).read_bytes())
        for name in manifest_value["files"]:
            raw_write(output / "source" / name, (HERE / name).read_bytes())
        raw_write(output / "source" / "SOURCE_MANIFEST.json", source_raw)
        materialized = materialize(args.base_checkout, output / "hepta", HERE,
            args.source_manifest, lock, output / "materialization")
        command = [lock["python"]["executable"], "-I", "-B",
            str(output / "source" / "run_qualification.py"),
            "--commit", args.commit, "--source-manifest", args.source_manifest,
            "--environment-lock", str(output / "environment.lock.json"),
            "--environment-sha256", args.environment_sha256,
            "--materialization", str(output / "materialization" / "MATERIALIZATION.json"),
            "--hepta-root", str(output / "hepta"), "--output", str(output / "science"),
            "--runtime-job-id", job_before["job_id"]]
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
        for name, row in recorded["files"].items():
            data = (science / name).read_bytes()
            if len(data) != row["bytes"] or sha256(data).hexdigest() != row["sha256"]:
                raise ValueError("science original differs")
        state["inner_passed"] = True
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
                "base-checkout", "output"):
        parser.add_argument("--" + key, required=True)
    raise SystemExit(main(parser.parse_args()))
