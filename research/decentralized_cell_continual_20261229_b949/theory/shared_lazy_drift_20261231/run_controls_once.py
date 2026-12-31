#!/usr/bin/env python3
"""Run only the frozen twelve stdlib controls once; preserve original logs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_identity(path):
    require(path.is_file() and not path.is_symlink(), "regular frozen file required")
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def source_identity(root, freeze):
    actual = {}
    for name, expected in freeze["files"].items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts,
                "invalid frozen source path")
        actual[name] = file_identity(root / relative)
        require(actual[name] == expected, "frozen source differs: " + name)
    return actual


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def main(argv=None):
    started = time.monotonic()
    require(__debug__ and sys.flags.optimize == 0, "optimized runner is not admitted")
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    require(len(args.source_commit) == 40
            and all(c in "0123456789abcdef" for c in args.source_commit), "invalid source commit")
    require(len(args.freeze_sha256) == 64
            and all(c in "0123456789abcdef" for c in args.freeze_sha256), "invalid freeze hash")
    root = Path(__file__).resolve().parent
    output = args.output
    require(output.is_absolute() and output.parent.resolve() == output.parent,
            "absolute existing output parent required")
    output.mkdir(mode=0o700, exist_ok=False)
    receipt = {
        "schema": "hepta.shared-lazy-drift.execution.v1",
        "status": "FAILED_OR_UNKNOWN",
        "source_commit": args.source_commit,
        "freeze_sha256": args.freeze_sha256,
        "source_directory": str(root),
        "output_directory": str(output),
        "scientific_forwards": 0, "scientific_fits": 0, "natural_samples": 0,
        "rust_execution": "NOT_RUN",
        "limits": {"wall_seconds": 30, "cpu_soft_seconds": 10, "cpu_hard_seconds": 12,
                   "address_space_bytes": 536870912, "per_log_file_bytes": 65536,
                   "combined_log_bytes": 131072},
        "runner_argv": sys.argv,
    }
    failure = None
    child = None
    freeze = None
    interpreter = Path(sys.executable).resolve()
    try:
        freeze_path = root / "SOURCE_FREEZE.json"
        frozen_raw = freeze_path.read_bytes()
        require(sha(frozen_raw) == args.freeze_sha256, "source-freeze identity differs")
        freeze = json.loads(frozen_raw)
        receipt["source_before"] = source_identity(root, freeze)
        receipt["interpreter_before"] = {
            "path": str(interpreter), **file_identity(interpreter),
            "version": sys.version, "platform": platform.platform(),
        }
        require(receipt["interpreter_before"] == freeze["interpreter"],
                "interpreter or platform differs")
        intent = json.loads((root / "CONTROL_INTENT.json").read_bytes())
        require(intent["python_tests"] == 12 and intent["rust_tests"] == 12,
                "fixed test roster differs")
        command = [str(interpreter), "-E", "-s", "-B",
                   str(root / "test_lazy_drift_reference.py")]
        receipt["child_argv"] = command
        with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
            child = subprocess.Popen(command, cwd=root,
                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                preexec_fn=child_limits, start_new_session=True)
            receipt["pid"] = child.pid
            remaining = 30 - (time.monotonic() - started)
            require(remaining > 0, "no control wall budget remains")
            try:
                receipt["returncode"] = child.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
                os.killpg(child.pid, signal.SIGKILL)
                receipt["returncode"] = child.wait(timeout=2)
                raise RuntimeError("fixed control wall budget exceeded")
        receipt["stdout"] = file_identity(output / "stdout.log")
        receipt["stderr"] = file_identity(output / "stderr.log")
        require(receipt["stdout"]["bytes"] + receipt["stderr"]["bytes"] <= 131072,
                "combined output exceeds bound")
        require(receipt["returncode"] == 0, "controls returned nonzero")
        summary = json.loads((output / "stdout.log").read_text())
        receipt["summary"] = summary
        require(summary["status"] == "passed" and summary["tests"] == 12
                and summary["failures"] == summary["errors"] == summary["skipped"] == 0,
                "finite controls did not all pass")
        require(summary["binary_prefixes"] == 6804
                and summary["binary_complete_paths"] == 6561, "enumeration coverage differs")
        log = (output / "stderr.log").read_text()
        actual_names = [line.split(" ", 1)[0] for line in log.splitlines()
                        if line.startswith("test_") and line.endswith(" ... ok")]
        require(actual_names == intent["test_names"], "executed test names differ")
        require(summary["scientific_forwards"] == summary["scientific_fits"]
                == summary["natural_samples"] == 0, "scope differs")
        receipt["status"] = "PASSED"
    except BaseException as error:
        failure = error
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=2)
            except BaseException as error:
                receipt["cleanup_error"] = {"type": type(error).__name__, "message": str(error)}
                receipt["status"] = "FAILED_OR_UNKNOWN"
                failure = failure or error
        try:
            receipt["freeze_after"] = file_identity(root / "SOURCE_FREEZE.json")
            require(receipt["freeze_after"]["sha256"] == args.freeze_sha256,
                    "freeze changed during execution")
            if freeze is not None:
                receipt["source_after"] = source_identity(root, freeze)
                receipt["interpreter_after"] = {
                    "path": str(interpreter), **file_identity(interpreter),
                    "version": sys.version, "platform": platform.platform(),
                }
                require(receipt["source_after"] == receipt.get("source_before")
                        and receipt["interpreter_after"] == receipt.get("interpreter_before"),
                        "source or interpreter changed")
        except BaseException as error:
            receipt["identity_error"] = {"type": type(error).__name__, "message": str(error)}
            receipt["status"] = "FAILED_OR_UNKNOWN"
            failure = failure or error
        receipt["elapsed_seconds"] = time.monotonic() - started
        if receipt["elapsed_seconds"] > 30:
            receipt["status"] = "FAILED_OR_UNKNOWN"
            receipt["wall_budget_exceeded"] = True
            failure = failure or RuntimeError("receipt wall budget exceeded")
        for name in ("stdout.log", "stderr.log"):
            path = output / name
            if path.is_file():
                receipt[name] = file_identity(path)
        (output / "EXECUTION.json").write_text(
            json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "output": str(output),
                      "elapsed_seconds": receipt["elapsed_seconds"]}, sort_keys=True))
    return 0 if failure is None and receipt["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

