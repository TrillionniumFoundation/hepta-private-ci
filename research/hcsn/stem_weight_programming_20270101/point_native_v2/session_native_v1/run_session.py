"""Run one frozen Session integration against independently admitted images."""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def checked_json(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("external identity mismatch: " + str(path))
    return json.loads(data)


def snapshot(root, expected, record_path):
    result = {"files": {}, "errors": []}
    for name, item in expected.items():
        try:
            path = root / name
            if not path.is_relative_to(root) or path.resolve(strict=True) != path:
                raise ValueError("noncanonical input path")
            result["files"][name] = identity(path)
            if result["files"][name] != item:
                result["errors"].append({"path": name, "error": "input changed", "expected": item})
        except Exception as exc:
            result["errors"].append({"path": name, "error": repr(exc)})
    write(record_path, result)
    if result["errors"]:
        raise ValueError("input identity failure; see " + str(record_path))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "point-run", "admission", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-source-lock", required=True)
    parser.add_argument("--expected-admission", required=True)
    args = parser.parse_args()
    source, point = args.source.resolve(strict=True), args.point_run.resolve(strict=True)
    admitted = args.admission.resolve(strict=True)
    output = args.output.resolve()
    for protected in (source, point, admitted):
        if output == protected or output.is_relative_to(protected):
            raise ValueError("output overlaps frozen input")
    output.mkdir(parents=False, exist_ok=False)
    started = time.monotonic_ns()
    report = {"schema": "hepta.native-session.one-shot.v1", "status": "failed",
              "automatic_retries": 0, "device_calls": 0, "gpu_used": False,
              "python": sys.version, "platform": platform.platform(), "errors": []}
    lock, admission = None, None
    try:
        lock = checked_json(source / "SOURCE_LOCK.json", args.expected_source_lock)
        if args.expected_admission != lock["root_admission_sha256"]:
            raise ValueError("admission differs from frozen source lock")
        admission = checked_json(admitted, args.expected_admission)
        if admission["status"] != "independently_checked_point_qualification_passed":
            raise ValueError("point qualification has not been independently admitted")
        if admission["source_sha"] != lock["point_source_commit"]:
            raise ValueError("point source differs from frozen Session consumer")
        report["numpy"] = importlib.metadata.version("numpy")
        if report["numpy"] != lock["numpy_version"]:
            raise ValueError("NumPy distribution differs from frozen input")
        if Path(__file__).resolve() != source / "run_session.py":
            raise ValueError("runner is outside frozen source")
        actual_runtime = {str(p.relative_to(source)) for p in (source / "runtime").rglob("*") if p.is_file()}
        expected_runtime = {name for name in lock["files"] if name.startswith("runtime/")}
        if actual_runtime != expected_runtime:
            raise ValueError("runtime contains missing or unreviewed modules")
        snapshot(source, lock["files"], output / "INPUTS_BEFORE.json")
        snapshot(point, admission["files"], output / "POINT_BEFORE.json")
        write(output / "AUTHORITY_BEFORE.json", {"source_lock": identity(source / "SOURCE_LOCK.json"),
                                               "admission": identity(admitted)})
        argv = [sys.executable, "-B", str(source / "qualify_session.py"),
                "--runtime", str(source / "runtime"), "--point", str(point / "build"),
                "--admission", str(point / "ADMISSION.json"),
                "--integer-parent", str(source / "integer/object_0"),
                "--integer-child", str(source / "integer/object_1"),
                "--parent", str(source / "inputs/strict_parent.json"),
                "--child", str(source / "inputs/recovery_child.json"),
                "--output", str(output / "qualification")]
        env = {key: value for key, value in os.environ.items() if key not in ("PYTHONPATH", "PYTHONHOME")}
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
        process = {"argv": argv, "cwd": str(output), "timeout_seconds": 60,
                   "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "python_environment": {k: env.get(k) for k in ("PYTHONPATH", "PYTHONHOME", "PYTHONDONTWRITEBYTECODE", "PYTHONNOUSERSITE")}}
        child_started = time.monotonic_ns()
        child = None
        try:
            with (output / "qualification.stdout").open("xb") as stdout, (output / "qualification.stderr").open("xb") as stderr:
                child = subprocess.Popen(argv, cwd=output, env=env, stdout=stdout, stderr=stderr)
                process["pid"] = child.pid
                try:
                    process.update(exit_code=child.wait(timeout=60), timed_out=False, status="completed")
                except subprocess.TimeoutExpired:
                    child.kill()
                    process.update(exit_code=child.wait(), timed_out=True, status="timed_out")
        except Exception:
            process.update(status="launch_or_wait_failed", error=traceback.format_exc())
            if child is not None and child.poll() is None:
                child.kill()
                process["exit_code"] = child.wait()
            raise
        finally:
            process["elapsed_ns"] = time.monotonic_ns() - child_started
            write(output / "PROCESS.json", process)
        if process["timed_out"] or process["exit_code"] != 0:
            raise ValueError("first Session qualification process failed")
        result = json.loads((output / "qualification/RESULT.json").read_text())
        report["qualification"] = result
        if not result["success"] or result["tests"] != 11 or result["failures"] or result["errors"] or result["skipped"]:
            raise ValueError("frozen eleven-case Session qualification did not pass")
        report["status"] = "passed"
    except Exception:
        report["errors"].append(traceback.format_exc())
    finally:
        for label, check in (
            ("INPUTS_AFTER", lambda: snapshot(source, lock["files"], output / "INPUTS_AFTER.json")),
            ("POINT_AFTER", lambda: snapshot(point, admission["files"], output / "POINT_AFTER.json")),
            ("AUTHORITY_AFTER", lambda: {"source_lock": identity(source / "SOURCE_LOCK.json"), "admission": identity(admitted)}),
        ):
            try:
                value = check()
                write(output / (label + ".json"), value)
                before = output / (label.replace("AFTER", "BEFORE") + ".json")
                if not before.exists() or json.loads(before.read_text()) != value:
                    raise ValueError("before/after identity mismatch: " + label)
            except Exception:
                report["status"] = "failed"
                report["errors"].append(traceback.format_exc())
        report["elapsed_ns"] = time.monotonic_ns() - started
        result_path = output / "qualification/RESULT.json"
        if result_path.exists():
            report["qualification_result"] = identity(result_path)
        report.update(source_lock_sha256=args.expected_source_lock, admission_sha256=args.expected_admission)
        write(output / "RUN_RESULT.json", report)
        files = {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
        write(output / "ARTIFACTS.json", {"files": files, "excludes": ["ARTIFACTS.json"]})
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
