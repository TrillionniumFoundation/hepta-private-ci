"""Single-use ordinary supervisor for the small exact reserve certificate.

The scientific source cannot spawn children. A fresh process receives CPU, wall,
address-space and file limits. No retry, source install or cloud submission.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with open(path, "xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.alarm(10)


def main():
    start, cpu = time.monotonic(), time.process_time()
    require(len(sys.argv) == 5, "archive protocol protocol_sha output")
    archive, protocol_path, expected_sha, output_name = sys.argv[1:]
    path = Path(protocol_path)
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected_sha, "frozen protocol SHA")
    protocol = json.loads(raw)
    require(protocol["status"] == "FROZEN_SINGLE_EVALUATION", "frozen execution")
    root = path.parent
    for name, expected in protocol["source_files"].items():
        require(pin((root / name).read_bytes()) == expected, "source whole pin: " + name)
    require(Path(archive).stat().st_size == protocol["original_archive"]["bytes"],
            "original input extent")
    output = Path(output_name)
    output.mkdir(exist_ok=False)
    save(output / "INTENT.safe.json", {
        "schema": "hepta-gd657-reserve-owner-intent-v1",
        "status": "SINGLE_INVOCATION_INTENT", "protocol": pin(raw),
        "original_archive": protocol["original_archive"],
        "budgets": protocol["budgets"], "retry_allowed": False,
        "original_runs_replayed": False,
    })
    deadline = start + 15
    out = open(output / "stdout.original.txt", "xb", buffering=0)
    err = open(output / "stderr.original.txt", "xb", buffering=0)
    child = None
    status, usage, kill_reason = None, None, None
    child_start = time.monotonic()
    try:
        child = subprocess.Popen([
            sys.executable, "-B", str(root / "certificate.py"),
            archive, protocol_path, expected_sha, str(output / "science"),
        ], stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            start_new_session=True, preexec_fn=limits, close_fds=True,
            env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                 "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"})
        while True:
            waited, status_value, usage_value = os.wait4(child.pid, os.WNOHANG)
            if waited == child.pid:
                status, usage = status_value, usage_value
                child.returncode = os.waitstatus_to_exitcode(status)
                break
            if time.monotonic() >= deadline:
                kill_reason = "OWNER_WALL_DEADLINE"
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                _, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
                break
            time.sleep(0.01)
    except BaseException:
        if child is not None and child.returncode is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            _, status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(status)
        raise
    finally:
        out.close()
        err.close()
    child_wall = time.monotonic() - child_start
    group_reaped = False
    try:
        os.killpg(child.pid, 0)
    except ProcessLookupError:
        group_reaped = True
    child_cpu = usage.ru_utime + usage.ru_stime
    result_path = output / "science" / "RESULT.safe.json"
    result = json.loads(result_path.read_bytes()) if result_path.exists() else None
    sources_after = all(pin((root / name).read_bytes()) == expected
                        for name, expected in protocol["source_files"].items())
    protocol_after = path.read_bytes() == raw
    measured_cpu = time.process_time() - cpu + child_cpu
    measured_wall = time.monotonic() - start
    qualified = (child.returncode == 0 and group_reaped and sources_after and protocol_after
                 and result is not None and result.get("status") == "COMPLETE"
                 and child_cpu < 5 and child_wall < 10
                 and measured_cpu < 10 and measured_wall < 15)
    receipt = {
        "schema": "hepta-gd657-reserve-owner-final-v1",
        "status": "COMPLETE" if qualified else "FAILED_OR_UNQUALIFIED",
        "child_exit_code": child.returncode, "child_wait_status": status,
        "child_signal": os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,
        "kill_reason": kill_reason, "primary_wait4_completed": True,
        "scientific_source_no_descendant_spawns": True,
        "process_group_absent_after_reap": group_reaped,
        "child_cpu_inclusive": child_cpu, "child_wall_inclusive": child_wall,
        "child_maxrss_kib": usage.ru_maxrss,
        "owner_self_plus_waited_child_cpu_before_final": measured_cpu,
        "owner_wall_before_final": measured_wall,
        "child_cost_nested_not_added_again": True,
        "owner_import_startup_final_receipt_and_exit_tails_measured": False,
        "whole_command_hard_cpu_quota_claim": False,
        "source_after_unchanged": sources_after, "protocol_after_unchanged": protocol_after,
        "source_protocol": pin(raw), "original_archive": protocol["original_archive"],
        "result_pin": pin(result_path.read_bytes()) if result_path.exists() else None,
        "result_certificate_status": result.get("certificate_status") if result else None,
        "scientific_retry_allowed": False,
    }
    save(output / "OWNER_FINAL.safe.json", receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if qualified else 1


if __name__ == "__main__":
    raise SystemExit(main())
