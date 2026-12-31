"""Verify inherited CPU600 contract, then exec the one frozen native driver."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

MIB = 1 << 20
KEPT = []
CLEANUP = []


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def error(stage, exc):
    KEPT.append(exc)
    row = {"stage": stage, "type": type(exc).__name__, "message": None}
    try:
        row["message"] = str(exc)[:2048]
    except BaseException as formatting:
        KEPT.append(formatting)
        row["formatting_error_type"] = type(formatting).__name__
    return row


def write(path, obj):
    raw = (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 65536, "child receipt cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        pos = 0
        while pos < len(raw):
            n = os.write(fd, raw[pos:])
            need(0 < n <= len(raw) - pos, "child receipt short write")
            pos += n
        os.fsync(fd)
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            CLEANUP.append(error("receipt_close", exc))


def main():
    control = None
    try:
        need(len(sys.argv) == 7, "fixed child argv")
        binary, model, inputs, output, control = map(Path, sys.argv[1:6])
        deadline = int(sys.argv[6]) / 1_000_000_000
        limits = {}
        for name, kind, maximum in (
            ("cpu", resource.RLIMIT_CPU, (550, 560)),
            ("as", resource.RLIMIT_AS, (16 << 30, 16 << 30)),
            ("fsize", resource.RLIMIT_FSIZE, (4 * MIB, 4 * MIB)),
        ):
            actual = resource.getrlimit(kind)
            need(all(0 < got <= cap for got, cap in zip(actual, maximum)), "inherited " + name)
            limits[name] = list(actual)
        need(limits["fsize"][0] >= 3495176, "frozen largest native group file must fit")
        affinity = sorted(os.sched_getaffinity(0))
        need(len(affinity) == 1, "CPU600 single affinity")
        nice_before = os.getpriority(os.PRIO_PROCESS, 0)
        if nice_before < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)
        remaining = deadline - time.monotonic()
        need(remaining > 0, "science deadline before exec")
        alarm = max(1, math.ceil(remaining))
        signal.alarm(alarm)
        write(control / "CHILD_RESOURCES.json", {
            "schema": "hepta.qvi.full-z0.child-resources.v1", "phase": "before_exec",
            "pid": os.getpid(), "pgid": os.getpgrp(), "sid": os.getsid(0),
            "limits": limits, "affinity": affinity, "nice_before": nice_before,
            "nice_after": os.getpriority(os.PRIO_PROCESS, 0), "alarm_seconds": alarm,
            "science_deadline_ns": int(sys.argv[6]), "python": sys.version,
            "executable": sys.executable, "isolated": sys.flags.isolated,
            "no_site": sys.flags.no_site, "dont_write_bytecode": sys.dont_write_bytecode,
            "raise_inherited_limits": False, "aggregate_quota_proved": False,
            "argv": [str(binary), str(model), str(inputs), str(output)],
        })
        need(not CLEANUP, "pre-exec receipt cleanup")
        os.execv(str(binary), [str(binary), str(model), str(inputs), str(output)])
        raise RuntimeError("exec unexpectedly returned")
    except BaseException as exc:
        primary = error("before_or_exec", exc)
        if control is not None:
            try:
                write(control / "CHILD_EXEC_FAILURE.json", {"primary": primary, "cleanup": CLEANUP})
            except BaseException as secondary:
                CLEANUP.append(error("exec_failure_receipt", secondary))
        try:
            sys.stderr.buffer.write((json.dumps({"primary": primary, "cleanup": CLEANUP}) + "\n").encode())
            sys.stderr.buffer.flush()
        except BaseException:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
