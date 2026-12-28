#!/usr/bin/env python3
"""Print only fixed-enum diagnostics for the isolated native Synapse job."""

import json
import os
import re
import stat
from contextlib import ExitStack
from pathlib import Path

RECEIPT_LIMIT = 1024 * 1024
LOG_LIMIT = 256 * 1024
STAGES = {
    b"dual_encrypted_dm_setup",
    b"human_login",
    b"agent_join_login",
    b"agent_pair_start",
    b"agent_pair_ready",
    b"first_encrypted_turn",
    b"outbound_post_send_pre_mark",
    b"network_disconnect_recovery",
    b"authority_probe",
    b"sidecar_recovery",
    b"agent_fault_isolation",
    b"generation_rollover",
}
STATUSES = {
    "failed": "failed",
    "business_test_passed_pending_external_teardown": "business_completed_pending_teardown",
}
STAGE = re.compile(rb"R4_STAGE ([a-z_]+):(start|done)")
CAPTURE = re.compile(r"[0-9]{3,6}-actual-just-test\.(stdout|stderr)", re.ASCII)


def read_bounded(path, limit, *, tail=False):
    """Open each absolute component without following links; never read special files."""
    try:
        if not path.is_absolute() or ".." in path.parts:
            return b""
        with ExitStack() as stack:

            def owned_open(name, flags, parent=None):
                fd = os.open(name, flags | os.O_NOFOLLOW, dir_fd=parent)
                stack.callback(os.close, fd)
                return fd

            current = owned_open("/", os.O_RDONLY | os.O_DIRECTORY)
            for directory in path.parts[1:-1]:
                current = owned_open(directory, os.O_RDONLY | os.O_DIRECTORY, current)
            fd = owned_open(path.name, os.O_RDONLY | os.O_NONBLOCK, current)
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                return b""
            if info.st_size > limit:
                if not tail:
                    return b""
                os.lseek(fd, info.st_size - limit, os.SEEK_SET)
                # Discard an initial partial line conservatively, even on a line boundary.
                return os.read(fd, limit).partition(b"\n")[2]
            return os.read(fd, limit)
    except (OSError, ValueError):
        return b""


def summarize(evidence):
    root = evidence / "native" / "qualification" / "runtime"
    try:
        item = json.loads(read_bounded(root / "EXECUTION_RESULT.json", RECEIPT_LIMIT))
    except (UnicodeError, ValueError, RecursionError):
        item = None
    if (
        not isinstance(item, dict)
        or item.get("schema") != "hepta.synapse.linux.execution.v1"
    ):
        return "unknown", "unknown"
    observed = item.get("status")
    status = (
        STATUSES.get(observed, "unknown") if isinstance(observed, str) else "unknown"
    )
    matches = set()
    commands = item.get("commands")
    for entry in commands[:256] if isinstance(commands, list) else []:
        if not isinstance(entry, dict):
            continue
        for kind in ("stdout", "stderr"):
            metadata = entry.get(kind)
            name = metadata.get("path") if isinstance(metadata, dict) else None
            if (
                isinstance(name, str)
                and CAPTURE.fullmatch(name)
                and name.endswith("." + kind)
            ):
                matches.add(name)
    if len({name.split("-", 1)[0] for name in matches}) > 1:
        return status, "unknown"
    phases = set()
    for name in matches:
        latest = None
        for line in read_bounded(
            root / "commands" / name, LOG_LIMIT, tail=True
        ).splitlines():
            stage = STAGE.fullmatch(line.strip())
            if stage and stage[1] in STAGES:
                latest = f"{stage[1].decode()}:{stage[2].decode()}"
        if latest:
            phases.add(latest)
    return status, next(iter(phases)) if len(phases) == 1 else "unknown"


if __name__ == "__main__":
    state, phase = summarize(Path(os.environ.get("EVIDENCE_ROOT", "")))
    print("### Synapse runtime diagnostic (not qualification)")
    print(f"- Runtime status: `{state}`")
    print(f"- Last observed allowlisted stage: `{phase}`")
