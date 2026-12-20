"""Kernel-backed Linux process lifetime identity for cold-stage evidence."""

import os
import sys
from pathlib import Path
from uuid import UUID

SCHEMA = "hepta.linux-process-identity.v1"
FIELDS = {
    "schema",
    "boot_id",
    "pid_namespace_device",
    "pid_namespace_inode",
    "starttime_ticks",
    "pid",
}


def validate_process_identity(value):
    """Validate retained evidence, without treating it as a live OS reading."""
    if type(value) is not dict or set(value) != FIELDS:
        raise ValueError("complete retained Linux process identity is required")
    if value["schema"] != SCHEMA or type(value["boot_id"]) is not str:
        raise ValueError("Linux process identity schema or boot ID differs")
    try:
        boot = UUID(value["boot_id"])
    except (ValueError, AttributeError) as error:
        raise ValueError("invalid Linux boot ID") from error
    if not boot.int or str(boot) != value["boot_id"]:
        raise ValueError("Linux boot ID must be a canonical nonzero UUID")
    for name, lower, upper in (
        ("pid_namespace_device", 0, 2**64 - 1),
        ("pid_namespace_inode", 1, 2**64 - 1),
        ("starttime_ticks", 0, 2**64 - 1),
        ("pid", 1, 2**31 - 1),
    ):
        item = value[name]
        if type(item) is not int or not lower <= item <= upper:
            raise ValueError("invalid Linux process identity field: " + name)
    return dict(value)


def read_process_identity():
    """Fail closed when the kernel's complete lifetime identity is unavailable."""
    if sys.platform != "linux":
        raise ValueError("cold-stage identity requires Linux procfs")
    try:
        pid = os.getpid()
        boot = (
            Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
        )
        namespace = os.stat("/proc/self/ns/pid")
        stat = Path("/proc/self/stat").read_bytes()
        opening, closing = stat.find(b" ("), stat.rfind(b") ")
        if opening < 1 or closing <= opening:
            raise ValueError("malformed /proc/self/stat process name")
        raw_pid, fields = stat[:opening], stat[closing + 2 :].split()
        # Fields after the final ') ' start at field 3; starttime is field 22.
        if (
            not raw_pid.isdigit()
            or int(raw_pid) != pid
            or len(fields) < 20
            or not fields[19].isdigit()
        ):
            raise ValueError("/proc/self/stat PID or starttime is invalid")
        return validate_process_identity(
            {
                "schema": SCHEMA,
                "boot_id": boot,
                "pid_namespace_device": namespace.st_dev,
                "pid_namespace_inode": namespace.st_ino,
                "starttime_ticks": int(fields[19]),
                "pid": pid,
            }
        )
    except (OSError, UnicodeError, ValueError) as error:
        raise ValueError("cannot read complete Linux process identity") from error


def require_distinct_process(retained):
    """Compare sealed admission evidence with the actual current kernel identity."""
    previous = validate_process_identity(retained)
    current = read_process_identity()
    if previous == current:
        raise ValueError("cold validation requires a different real process")
    return current
