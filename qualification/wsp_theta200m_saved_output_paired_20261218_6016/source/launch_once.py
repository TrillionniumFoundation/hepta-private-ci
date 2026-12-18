"""One-shot saved-output verifier launcher. This module has not been executed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest_file(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read_pin(pin):
    path = Path(pin["path"])
    info = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(info.st_mode) and info.st_size == pin["bytes"], "pin file")
    require(digest_file(path) == pin["sha256"], "pin SHA256")
    return path


def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--envelope", required=True)
    parser.add_argument("--envelope-sha256", required=True)
    parser.add_argument("--approval", required=True)
    parser.add_argument("--approval-sha256", required=True)
    args = parser.parse_args()
    envelope_path = Path(args.envelope)
    require(digest_file(envelope_path) == args.envelope_sha256, "envelope identity")
    envelope = json.loads(envelope_path.read_bytes())
    require(envelope["scope"] == "one_stdlib_saved_output_audit_zero_model", "scope")
    pins = envelope["pins"]
    for pin in pins.values():
        read_pin(pin)
    python = Path(envelope["python"]["path"])
    require(python == Path(sys.executable).resolve(), "launcher interpreter path")
    read_pin(envelope["python"])
    approval_path = Path(args.approval)
    require(digest_file(approval_path) == args.approval_sha256, "approval identity")
    approval = json.loads(approval_path.read_bytes())
    require(approval["approved"] is True
            and approval["envelope_sha256"] == args.envelope_sha256
            and approval["protocol_sha256"] == pins["protocol"]["sha256"]
            and approval["worker_sha256"] == pins["worker"]["sha256"],
            "approval scope")
    protocol = json.loads(Path(pins["protocol"]["path"]).read_bytes())
    require(protocol["status"] == "FROZEN_FOR_ONE_SAVED_OUTPUT_AUDIT", "draft")
    require(protocol["worker_sha256"] == pins["worker"]["sha256"], "worker binding")
    for row in protocol["inputs"]:
        read_pin({"path": str(Path(protocol["input_root"]) / row["relative_path"]),
                  "bytes": row["bytes"], "sha256": row["sha256"]})
    budgets = envelope["budgets"]
    require(budgets == {"worker_cpu_soft_seconds": 5, "worker_cpu_hard_seconds": 6,
                       "worker_address_space_bytes": 268435456, "affinity_cores": 1,
                       "subprocess_wall_seconds": 15, "cleanup_wall_seconds": 2,
                       "parent_cpu_soft_seconds": 5, "parent_cpu_hard_seconds": 7},
            "resource envelope")
    hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
    require(hard == resource.RLIM_INFINITY or hard >= 7, "inherited CPU hard limit")
    affinity_cpu = envelope["affinity_cpu"]
    require(type(affinity_cpu) is int and affinity_cpu in os.sched_getaffinity(0),
            "frozen affinity")
    output_root = Path(envelope["output_root"])
    free = os.statvfs(output_root.parent)
    require(free.f_bavail * free.f_frsize >= 64 * 1024 * 1024, "64MiB storage floor")
    require(not output_root.exists(), "output already exists")
    intent = {
        "schema": "theta.saved-output.audit.launch-intent.v1",
        "envelope_sha256": args.envelope_sha256,
        "approval_sha256": args.approval_sha256,
        "protocol_sha256": pins["protocol"]["sha256"],
        "worker_sha256": pins["worker"]["sha256"],
        "attempt": 1, "automatic_retries": 0,
        "new_model_forward": 0, "new_optimizer": 0,
    }
    write_new(ROOT / "LAUNCH_INTENT.json",
              (json.dumps(intent, sort_keys=True, indent=2) + "\n").encode())
    output_root.mkdir(mode=0o700, exist_ok=False)
    command = [
        str(python), "-I", "-S", pins["bootstrap"]["path"],
        pins["worker"]["path"], pins["protocol"]["path"], pins["protocol"]["sha256"],
        str(output_root / "RESULT.json"), str(affinity_cpu),
    ]
    child = None
    returncode = None
    timed_out = False
    launch_error = None
    started = time.monotonic()
    # There is deliberately no preexec_fn. The new child sets its own budgets.
    with (output_root / "STDOUT.raw").open("xb") as stdout, \
            (output_root / "STDERR.raw").open("xb") as stderr:
        try:
            child = subprocess.Popen(command, stdout=stdout, stderr=stderr,
                                     cwd=ROOT, start_new_session=True,
                                     env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                                          "LC_ALL": "C.UTF-8", "PYTHONHASHSEED": "0"})
            # Lower the parent only after the child has inherited a sufficient hard limit.
            resource.setrlimit(resource.RLIMIT_CPU, (5, 7))
            try:
                returncode = child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(child.pid, signal.SIGKILL)
                try:
                    returncode = child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    launch_error = "child not reaped within cleanup bound"
        except BaseException as exc:
            launch_error = type(exc).__name__ + ": " + str(exc)
            if child is not None and child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
                try:
                    returncode = child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
        finally:
            stdout.flush()
            stderr.flush()
    receipt = {
        **intent, "schema": "theta.saved-output.audit.execution-receipt.v1",
        "command": command, "pid": child.pid if child is not None else None,
        "returncode": returncode, "timed_out": timed_out, "launch_error": launch_error,
        "wall_seconds_from_popen_stage": time.monotonic() - started,
        "worker_result_exists": (output_root / "RESULT.json").is_file(),
        "budgets": budgets,
        "limit_scope": "CPU and address-space limits are per process; parent separately bounded.",
    }
    write_new(output_root / "EXECUTION_RECEIPT.json",
              (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode())
    print(json.dumps(receipt, sort_keys=True))
    return 0 if returncode == 0 and not timed_out and launch_error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())

