"""Bounded child controller; original coupling files are never modified."""
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import stat
import sys
import time

MIB = 1 << 20
FREEZE_SHA256 = "d9222d226cdff7609c05ffa2c9e85920089ee96f7a1256f0bf777b47aa9dd5eb"
KEEP = []
CLEANUP = []


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def describe(stage, exc):
    KEEP.append(exc)
    row = {"stage": stage, "type": type(exc).__name__, "message": None}
    try:
        row["message"] = str(exc)[:2048]
    except BaseException as extra:
        KEEP.append(extra)
        row["formatting_error_type"] = type(extra).__name__
    return row


def close_fd(fd, stage):
    try:
        os.close(fd)
    except BaseException as exc:
        CLEANUP.append(describe(stage, exc))


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def write_new(path, value):
    data = encode(value)
    need(len(data) <= 65536, "control JSON cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(data):
            n = os.write(fd, data[offset:])
            need(0 < n <= len(data) - offset, "control short write")
            offset += n
        os.fsync(fd)
    finally:
        close_fd(fd, "control_file_close")


def read_file(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= maximum,
             "bounded regular source")
        parts, count = [], 0
        while True:
            block = os.read(fd, min(65536, maximum + 1 - count))
            if not block:
                break
            parts.append(block)
            count += len(block)
            need(count <= maximum, "source overflow")
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid",
                  "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(before, key) == getattr(after, key) for key in fields),
             "source changed during read")
        return b"".join(parts)
    finally:
        close_fd(fd, "source_file_close")


def limit(kind, desired):
    old = resource.getrlimit(kind)
    infinity = resource.RLIM_INFINITY
    need(all(have == infinity or have >= want for have, want in zip(old, desired)),
         "inherited resource limit below requested child contract")
    resource.setrlimit(kind, desired)
    need(resource.getrlimit(kind) == desired, "child resource limit readback")
    return {"before": list(old), "after": list(desired)}


def main():
    began = time.monotonic_ns()
    control = None
    report = {"schema": "ndu-coupling-child-control-v1", "primary": None,
              "cleanup": CLEANUP, "entry_attempted": False, "entry_returned": False,
              "entry_exit_code": None, "aggregate_resources_proved": False}
    status = 1
    try:
        need(len(sys.argv) == 4, "fixed child argv")
        source, output, control = map(Path, sys.argv[1:])
        need(source.is_absolute() and output.is_absolute() and control.is_absolute(),
             "absolute owned paths")
        need(output != source and source not in output.parents,
             "scientific output outside source")
        applied = {
            "cpu": limit(resource.RLIMIT_CPU, (50, 55)),
            "address_space": limit(resource.RLIMIT_AS, (256 * MIB, 256 * MIB)),
            "file_size": limit(resource.RLIMIT_FSIZE, (4 * MIB, 4 * MIB)),
            "open_files": limit(resource.RLIMIT_NOFILE, (64, 64)),
        }
        allowed = sorted(os.sched_getaffinity(0))
        need(bool(allowed), "nonempty CPU affinity")
        os.sched_setaffinity(0, {allowed[0]})
        nice_before = os.getpriority(os.PRIO_PROCESS, 0)
        if nice_before < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)
        signal.alarm(60)
        resources = {
            "schema": "ndu-coupling-child-resources-v1", "limits": applied,
            "affinity_before": allowed, "affinity_after": sorted(os.sched_getaffinity(0)),
            "nice_before": nice_before, "nice_after": os.getpriority(os.PRIO_PROCESS, 0),
            "alarm_seconds": 60, "python": sys.version, "executable": sys.executable,
            "pid": os.getpid(), "pgid": os.getpgrp(), "sid": os.getsid(0),
            "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
            "dont_write_bytecode": sys.dont_write_bytecode,
            "cgroup_created": False, "aggregate_resources_proved": False,
        }
        need(resources["affinity_after"] == [allowed[0]] and resources["nice_after"] >= 15,
             "CPU/nice readback")
        write_new(control / "CHILD_RESOURCES.json", resources)
        freeze_raw = read_file(source / "SOURCE_FREEZE.json", 65536)
        need(len(freeze_raw) == 3038 and hashlib.sha256(freeze_raw).hexdigest() == FREEZE_SHA256,
             "original freeze complete identity")
        freeze = json.loads(freeze_raw)
        for item in freeze["files"]:
            name = item["name"]
            need(Path(name).name == name and name not in (".", ".."),
                 "fixed flat source member")
            raw = read_file(source / name, item["bytes"])
            need(len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"],
                 "scientific source binding")
        need(not CLEANUP, "source/control cleanup failed")
        sys.path.insert(0, str(source))
        sys.argv = [str(source / "QUALIFY_COUPLINGS.py"), "--output", str(output)]
        report["entry_attempted"] = True
        try:
            runpy.run_path(sys.argv[0], run_name="__main__")
        except SystemExit as exc:
            need(type(exc.code) is int, "integer scientific exit status required")
            report["entry_exit_code"] = exc.code
            report["entry_returned"] = True
            need(exc.code == 0, "scientific entry returned nonzero")
        else:
            raise RuntimeError("scientific entry did not use its frozen SystemExit contract")
        status = 0
    except BaseException as exc:
        report["primary"] = describe("child_control", exc)
    finally:
        report["elapsed_ns"] = time.monotonic_ns() - began
        try:
            usage = resource.getrusage(resource.RUSAGE_SELF)
            report["resource_usage_self"] = {"user_seconds": usage.ru_utime,
                                             "system_seconds": usage.ru_stime}
        except BaseException as exc:
            CLEANUP.append(describe("resource_usage", exc))
        report["status_before_receipt"] = "PASS" if status == 0 and not CLEANUP else "FAIL"
        try:
            need(control is not None, "child control path unavailable")
            write_new(control / "CHILD_CONTROL.json", report)
        except BaseException as exc:
            if report["primary"] is None:
                report["primary"] = describe("child_receipt_write", exc)
            else:
                CLEANUP.append(describe("child_receipt_write", exc))
            status = 1
        try:
            signal.alarm(0)
        except BaseException as exc:
            CLEANUP.append(describe("alarm_cancel", exc))
    return 0 if status == 0 and not CLEANUP else 1


if __name__ == "__main__":
    raise SystemExit(main())
