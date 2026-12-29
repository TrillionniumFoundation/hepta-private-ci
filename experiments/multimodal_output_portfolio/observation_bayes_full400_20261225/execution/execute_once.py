"""Actual one-attempt supervisor; no model imports and no automatic retry."""
import time
ENTERED = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import traceback
import zipfile


def record(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def validate_directory(root, manifest_name, expected=None):
    data = (root/manifest_name).read_bytes()
    if expected is not None and hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("The fixed manifest bytes differ")
    manifest = json.loads(data)
    for name, expected_file in manifest["files"].items():
        candidate = root/name
        if (candidate.is_symlink() or not candidate.resolve().is_relative_to(root.resolve())
                or record(candidate) != expected_file):
            raise ValueError("A fixed source or executor member differs: "+name)
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--published-commit", required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(exist_ok=False)
    transport = args.output.with_name(args.output.name+".original.zip")
    process, outcome, failure = None, "NO_CHILD", None
    started, returned, returncode = None, None, None
    deadline = ENTERED+120.
    try:
        executor_root = Path(__file__).resolve().parent
        executor_manifest = validate_directory(executor_root, "EXECUTOR_MANIFEST.json")
        plan = json.loads((executor_root/"PLAN_FIXED.json").read_text())
        if (len(args.published_commit) != 40
                or any(c not in "0123456789abcdef" for c in args.published_commit)):
            raise ValueError("An immutable published complete-source commit is required")
        python = Path(plan["python_executable"])
        if (Path(sys.executable).resolve() != python.resolve()
                or record(python)["sha256"] != plan["python_executable_sha256"]):
            raise ValueError("The supervisor is not using the fixed CPython executable")
        source = args.source.resolve()
        manifest = validate_directory(source, "SOURCE_MANIFEST.json", plan["source_manifest_sha256"])
        available = shutil.disk_usage(args.output.parent).free
        if available < 128*1024*1024 or transport.exists():
            raise ValueError("Insufficient original-retention space or an existing transport")
        snapshot = args.output/"source"
        snapshot.mkdir()
        for name in (*manifest["files"], "SOURCE_MANIFEST.json"):
            target = snapshot/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source/name, target)
        validate_directory(snapshot, "SOURCE_MANIFEST.json", plan["source_manifest_sha256"])
        executor_snapshot = args.output/"executor"
        executor_snapshot.mkdir()
        for name in (*executor_manifest["files"], "EXECUTOR_MANIFEST.json"):
            shutil.copyfile(executor_root/name, executor_snapshot/name)
        env = os.environ.copy()
        env.update({key: "1" for key in plan["thread_variables"]})
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        command = [str(python), str(snapshot/"run_observation_qualification.py"),
            "--source-manifest", plan["source_manifest_sha256"], "--source-commit", args.published_commit,
            "--output", str(args.output/"science")]
        write(args.output/"CHILD_INTENT.json", {"command": command, "source_commit": args.published_commit,
            "source_manifest": plan["source_manifest_sha256"], "entry_monotonic": ENTERED,
            "outer_deadline_monotonic": deadline, "child_wall_seconds": 90,
            "free_bytes_at_admission": available, "retry_count": 0})
        with (args.output/"stdout.raw").open("xb") as out, (args.output/"stderr.raw").open("xb") as err:
            # Recheck AFTER durable intent and stream creation, immediately before Popen.
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Admission I/O exhausted the outer launch deadline")
            started = time.monotonic()
            process = subprocess.Popen(command, cwd=snapshot, env=env,
                                       stdout=out, stderr=err, start_new_session=True)
            outcome = "RUNNING"
            child_deadline = min(deadline, started+90.)
            write(args.output/"CHILD_STARTED.json", {"pid": process.pid, "started_monotonic": started,
                                                      "wait_deadline_monotonic": child_deadline})
            try:
                remaining = child_deadline-time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, 0.)
                returncode = process.wait(timeout=remaining)
                outcome = "RETURNED"
            except subprocess.TimeoutExpired:
                outcome = "TIMED_OUT"
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    returncode = process.wait(timeout=2.)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    returncode = process.wait(timeout=2.)
            returned = time.monotonic()
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            try:
                returncode = process.wait(timeout=2.)
                outcome = "FAILED_SUPERVISOR_CHILD_TERMINATED"
            except subprocess.TimeoutExpired:
                outcome = "TERMINATION_UNCONFIRMED"
        elif process is None:
            outcome = "FAILED_PRELAUNCH"
        else:
            returncode = process.returncode
            outcome = "FAILED_SUPERVISOR_CHILD_RETURNED"
    finally:
        receipt = {"outcome": outcome, "returncode": returncode, "failure": failure,
            "observed_child_poll": None if process is None else process.poll(),
            "started_monotonic": started, "returned_monotonic": returned,
            "elapsed_before_archive": time.monotonic()-ENTERED, "retry_count": 0,
            "deadline_scope": "admission/wait accounting; parent I/O and scheduling are not hard real time"}
        write(args.output/"EXECUTION.json", receipt)
        files = {str(path.relative_to(args.output)): record(path)
                 for path in sorted(args.output.rglob("*")) if path.is_file()}
        write(args.output/"FILE_MANIFEST.json", {"files": files})
        with zipfile.ZipFile(transport, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for path in sorted(args.output.rglob("*")):
                if path.is_file():
                    archive.write(path, str(path.relative_to(args.output)))
        transport_record = record(transport)
        write(args.output.with_name(args.output.name+".TRANSPORT.json"),
              {**transport_record, "path": str(transport), "cap_bytes": 32 << 20,
               "within_cap": transport_record["bytes"] <= 32 << 20})
    return 0 if outcome == "RETURNED" and returncode == 0 and transport_record["bytes"] <= 32 << 20 else 1


if __name__ == "__main__":
    sys.exit(main())
