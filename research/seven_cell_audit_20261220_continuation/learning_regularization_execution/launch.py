"""Single explicit local phase invocation with retained outer process accounting."""

import argparse
import datetime
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

ENTRY = "research/seven_cell_audit_20261220_continuation/learning_regularization/run.py"


def file_pin(path):
    raw = Path(path).read_bytes()
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def retain(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    return file_pin(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--launcher-pin", required=True)
    parser.add_argument(
        "--phase",
        required=True,
        choices=("fixture", "fit", "seal-fit", "calibrate", "confirm"),
    )
    parser.add_argument("--indices")
    parser.add_argument("--fit-pin")
    parser.add_argument("--calibration-pin")
    parser.add_argument("--timeout-seconds", required=True, type=int)
    args = parser.parse_args()
    if not 1 <= args.timeout_seconds <= 600:
        raise ValueError("bounded explicit phase timeout required")
    root, output = Path(args.root).resolve(), Path(args.output).resolve()
    own = Path(__file__).resolve()
    if file_pin(own)["sha256"] != args.launcher_pin:
        raise ValueError("external launcher pin differs")
    if file_pin(root / "SOURCE_MANIFEST.json")["sha256"] != args.source_pin:
        raise ValueError("external source manifest differs")
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_bytes())
    inputs = {
        "SOURCE_MANIFEST.json": file_pin(root / "SOURCE_MANIFEST.json"),
        "PROTOCOL.json": file_pin(root / "PROTOCOL.json"),
    }
    for name, expected in manifest["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("source-relative path required")
        actual = file_pin(root / "source" / name)
        if actual != {"sha256": expected["sha256"], "bytes": expected["bytes"]}:
            raise ValueError("source file differs before launching")
        inputs["source/" + name] = actual
    if args.fit_pin:
        inputs["FIT_SEAL.json"] = file_pin(root / "FIT_SEAL.json")
        if inputs["FIT_SEAL.json"]["sha256"] != args.fit_pin:
            raise ValueError("fit barrier differs before launching")
    if args.calibration_pin:
        inputs["CALIBRATION_SEAL.json"] = file_pin(root / "CALIBRATION_SEAL.json")
        if inputs["CALIBRATION_SEAL.json"]["sha256"] != args.calibration_pin:
            raise ValueError("calibration barrier differs before launching")
    command = [
        sys.executable,
        "-B",
        str(root / "source" / ENTRY),
        "--root",
        str(root),
        "--phase",
        args.phase,
        "--source-pin",
        args.source_pin,
    ]
    for key in ("indices", "fit_pin", "calibration_pin"):
        value = getattr(args, key)
        if value is not None:
            command += ["--" + key.replace("_", "-"), value]
    output.mkdir(parents=True, exist_ok=False)
    environment = dict(os.environ)
    limits = {
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    environment.update(limits)
    retain(
        output / "INPUT.json",
        {
            "command": command,
            "phase": args.phase,
            "indices": args.indices,
            "files": inputs,
            "launcher": file_pin(own),
            "timeout_seconds": args.timeout_seconds,
            "environment_overrides": limits,
            "automatic_retry": False,
            "cloud_submission": False,
        },
    )
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    started_utc = datetime.datetime.now(datetime.UTC).isoformat()
    started = time.perf_counter_ns()
    cpu = time.process_time_ns()
    code, error = None, None
    with (
        (output / "stdout.log").open("xb") as stdout,
        (output / "stderr.log").open("xb") as stderr,
    ):
        try:
            completed = subprocess.run(
                command,
                cwd=root,
                env=environment,
                stdout=stdout,
                stderr=stderr,
                timeout=args.timeout_seconds,
                check=False,
            )
            code = completed.returncode
        except (subprocess.TimeoutExpired, OSError) as failure:
            error = repr(failure)
        finally:
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    wall, parent_cpu = time.perf_counter_ns() - started, time.process_time_ns() - cpu
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    ended_child_utc = datetime.datetime.now(datetime.UTC).isoformat()
    changes = []
    for name, expected in inputs.items():
        try:
            if file_pin(root / name) != expected:
                changes.append(name)
        except OSError as failure:
            changes.append({"path": name, "error": repr(failure)})
    if file_pin(own)["sha256"] != args.launcher_pin:
        changes.append("launcher")
    result = {
        "status": "PASS"
        if code == 0 and not error and not changes
        else "FAILED_OR_INCOMPLETE",
        "exit_code": code,
        "error": error,
        "started_utc": started_utc,
        "ended_utc": ended_child_utc,
        "recorded_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "wall_ns": wall,
        "launcher_process_cpu_ns": parent_cpu,
        "children_user_seconds": after.ru_utime - usage.ru_utime,
        "children_system_seconds": after.ru_stime - usage.ru_stime,
        "source_and_barrier_inputs_changed": changes,
        "input_files": len(inputs),
        "files": {
            name: file_pin(output / name)
            for name in ("INPUT.json", "stdout.log", "stderr.log")
        },
        "pid": os.getpid(),
        "pid_namespace": os.readlink("/proc/self/ns/pid"),
        "automatic_retry": False,
        "scope": "One child process, including interpreter/imports/log persistence; source snapshot hashing outside the reported child interval.",
    }
    pin = retain(output / "OUTCOME.json", result)
    print(
        json.dumps({"status": result["status"], "outcome": pin, "output": str(output)})
    )
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
