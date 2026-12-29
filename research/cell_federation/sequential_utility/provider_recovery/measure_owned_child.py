#!/usr/bin/env python3
"""Retain one owned Rust control child's real process usage; no result authority."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import struct
import subprocess
import sys
import time


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(part)
    return value.hexdigest()


def retain(path, document):
    raw = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return raw


def handoff(args, receipt, raw):
    if not args.parent_handoff:
        return True
    if (receipt.get("raw_wait_status") is None
            or receipt.get("cpu", {}).get("state") != "observed_wait4_rusage"
            or receipt.get("child_exit_code") is None):
        return False
    if len(raw) > 65_536:
        raise ValueError("bounded original receipt")
    frame = struct.pack(">8sQQQQiiQdd32sI", b"HPWAIT01",
        receipt["collector_pid"], receipt["owned_group_id"],
        receipt["child_pid"], receipt["child_group_id"],
        receipt["raw_wait_status"], receipt["child_exit_code"],
        receipt["wall_nanoseconds"], receipt["cpu"]["user_seconds"],
        receipt["cpu"]["system_seconds"], hashlib.sha256(raw).digest(),
        1 if receipt["complete"] else 0)
    if len(frame) != 108:
        raise ValueError("exact wait4 handoff width")
    temporary = args.receipt.with_suffix(".wait4.tmp")
    marker = args.receipt.with_suffix(".wait4")
    with temporary.open("xb") as stream:
        stream.write(frame)
        stream.flush()
        os.fsync(stream.fileno())
    # Publish an entire new record. Existing marker names are never replaced.
    os.link(temporary, marker)
    temporary.unlink()
    ready, _, _ = select.select([sys.stdin.buffer], [], [], 5.0)
    acknowledged = bool(ready) and os.read(sys.stdin.fileno(), 1) == b"R"
    retain(args.receipt.with_suffix(".handoff.json"), {
        "schema": "hepta-owned-control-parent-handoff-v1",
        "collector_pid": os.getpid(), "owned_group_id": os.getpgrp(),
        "original_receipt_sha256": hashlib.sha256(raw).hexdigest(),
        "wait4_frame_sha256": hashlib.sha256(frame).hexdigest(),
        "parent_acknowledged": acknowledged, "authority": False})
    return acknowledged


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--parent-handoff", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or not args.receipt.parent.is_dir() or args.receipt.exists():
        raise ValueError("one command and a new receipt in an existing private directory are required")
    if args.parent_handoff and os.getpgrp() != os.getpid():
        raise ValueError("parent must create a fresh collector-led process group")
    executable = Path(command[0]).resolve(strict=True)
    before = digest(executable)
    receipt = {
        "schema": "hepta-original-result-owned-child-process-v1",
        "command": command, "cwd": os.getcwd(), "collector_pid": os.getpid(),
        "parent_handoff": args.parent_handoff, "owned_group_id": os.getpgrp(),
        "executable": str(executable), "executable_sha256_before": before,
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "timeout_seconds": 25,
        "scope": "One actual Rust child process including harness startup and its owned waited descendants. Collector CPU, digesting, receipt writes and parent handoff are excluded. Wall spans spawn through wait4; no subtraction between separate invocations.",
        "synthetic_fixture": True,
        "native_inference_or_training_cost_complete": False,
        "source_independence_or_prospectivity_established": False,
        "release_authority": False, "reward_authority": False, "complete": False,
    }
    retain(args.receipt.with_suffix(".start.json"), receipt)
    started = time.monotonic_ns()
    child = None
    status = None
    usage = None
    timed_out = False
    error = None

    def stop_owned_child():
        if args.parent_handoff:
            # The registered helper has no process-spawning provider. The
            # parent's unreaped collector/group lease covers exceptional tails.
            child.kill()
        else:
            os.killpg(child.pid, signal.SIGKILL)

    try:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL,
            start_new_session=not args.parent_handoff)
        receipt["child_pid"] = child.pid
        receipt["child_group_id"] = os.getpgid(child.pid)
        if args.parent_handoff and receipt["child_group_id"] != os.getpid():
            raise ValueError("actual helper escaped the parent's owned group")
        while True:
            pid, status, usage = os.wait4(child.pid, os.WNOHANG)
            if pid == child.pid:
                break
            if time.monotonic_ns() - started >= 25_000_000_000:
                timed_out = True
                stop_owned_child()
                _, status, usage = os.wait4(child.pid, 0)
                break
            time.sleep(0.02)
        child.returncode = os.waitstatus_to_exitcode(status)
        receipt["complete"] = not timed_out
    except BaseException as failure:
        error = repr(failure)
        if child is not None and child.returncode is None:
            try:
                stop_owned_child()
                _, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
            except (OSError, ChildProcessError) as cleanup:
                receipt["cleanup_error"] = repr(cleanup)
    receipt["child_launched"] = child is not None
    receipt["child_exit_code"] = child.returncode if child is not None else None
    receipt["raw_wait_status"] = status if child is not None and child.returncode is not None else None
    receipt["wall_nanoseconds"] = time.monotonic_ns() - started
    receipt["timed_out"] = timed_out
    receipt["exception"] = error
    receipt["ended_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if usage is not None:
        receipt["cpu"] = {
            "state": "observed_wait4_rusage", "user_seconds": usage.ru_utime,
            "system_seconds": usage.ru_stime,
            "total_seconds": usage.ru_utime + usage.ru_stime,
            "max_rss": usage.ru_maxrss,
            "max_rss_unit": "bytes" if sys.platform == "darwin" else "KiB_on_Linux",
        }
    else:
        receipt["cpu"] = {"state": "unavailable"}
    try:
        receipt["executable_sha256_after"] = digest(executable)
        if receipt["executable_sha256_after"] != before:
            receipt["complete"] = False
            receipt["identity_error"] = "executable changed"
    except OSError as failure:
        receipt["complete"] = False
        receipt["identity_error"] = repr(failure)
    receipt["complete"] = receipt["complete"] and error is None
    raw = retain(args.receipt, receipt)
    acknowledged = handoff(args, receipt, raw)
    if timed_out:
        return 124
    if error is not None or not receipt["complete"] or not acknowledged:
        return 2
    code = child.returncode
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    raise SystemExit(main())
