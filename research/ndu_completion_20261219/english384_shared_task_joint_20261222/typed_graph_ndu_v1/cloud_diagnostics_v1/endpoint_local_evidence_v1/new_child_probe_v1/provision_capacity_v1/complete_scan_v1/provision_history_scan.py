"""Complete, bounded provisioning-history validation for an admitted manager revision.

The caller MUST hold the same Journal.locked() exclusive lock used by every
writer of this provisioning namespace. This module performs no writes or RPCs.
It does not change Journal.records() or its original 1024-record contract.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import time
from pathlib import Path

PROFILE = "hepta.colab.complete-kernel-conflict-scan.v1"
MAX_ENTRIES = 2048
MAX_RECORDS = 2048
PAGE_RECORDS = 256
MAX_RECORD_BYTES = 1 << 20
MAX_READ_BYTES = 4 << 20
MAX_READ_CALLS = 4096
WORK_NS = 15_000_000_000
CHUNK_BYTES = 65536


def _metadata(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def scan_kernel_unknown_locked(journal, current_key, endpoint, *,
                               open_status_parent, failure_type):
    """Return a decision only after every original JSON file was validated.

    These callbacks are the installed manager's original validated-parent
    opener and BootstrapError class. The original key/path rule is called
    through journal.path. A successful report is about the lock-held scan,
    not an authorization to mutate the provider.
    """
    started = time.monotonic_ns()
    deadline = started + WORK_NS

    def fail(code):
        raise failure_type(code)

    def tick():
        if time.monotonic_ns() >= deadline:
            fail("PROVISIONING_HISTORY_SCAN_DEADLINE")

    provision = Path(journal.provision)
    current_path = journal.path(current_key)
    if (not provision.is_absolute() or current_path.parent != provision
            or not isinstance(endpoint, str) or not endpoint):
        fail("PROVISIONING_HISTORY_SCAN_ARGUMENT")
    root_fd, unused_name = open_status_parent(str(provision / ".history-scan"))
    del unused_name
    total_read = 0
    read_calls = 0
    reads = 0
    pages = []
    complete_rows = []
    conflicts = 0
    try:
        root_before = _metadata(os.fstat(root_fd))
        named_before = _metadata(os.stat(provision, follow_symlinks=False))
        if (root_before != named_before
                or not stat.S_ISDIR(root_before[2])
                or root_before[3] != os.geteuid()
                or root_before[2] & 0o077):
            fail("PROVISIONING_HISTORY_DIRECTORY_UNSAFE")

        def inventory():
            tick()
            rows = []
            with os.scandir(root_fd) as iterator:
                for entry in iterator:
                    tick()
                    if len(rows) >= MAX_ENTRIES:
                        fail("PROVISIONING_HISTORY_ENTRY_LIMIT")
                    info = os.stat(entry.name, dir_fd=root_fd,
                                   follow_symlinks=False)
                    rows.append((entry.name, _metadata(info)))
            rows.sort(key=lambda item: item[0])
            if len({name for name, _ in rows}) != len(rows):
                fail("PROVISIONING_HISTORY_DUPLICATE_NAME")
            return rows

        before = inventory()
        selected = [(name, pin) for name, pin in before if name.endswith(".json")]
        if len(selected) > MAX_RECORDS:
            fail("PROVISIONING_HISTORY_RECORD_LIMIT")
        planned_bytes = 0
        for name, pin in selected:
            if (not stat.S_ISREG(pin[2]) or pin[3] != os.geteuid()
                    or pin[5] != 1 or pin[2] & 0o077):
                fail("STATE_FILE_NOT_PRIVATE")
            if pin[6] < 0 or pin[6] > MAX_RECORD_BYTES:
                fail("STATE_TOO_LARGE")
            planned_bytes += pin[6]
            if planned_bytes > MAX_READ_BYTES:
                fail("PROVISIONING_HISTORY_BYTE_LIMIT")

        for page_start in range(0, len(selected), PAGE_RECORDS):
            tick()
            page_rows = []
            page_bytes = 0
            for name, expected in selected[page_start:page_start + PAGE_RECORDS]:
                tick()
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                             dir_fd=root_fd)
                try:
                    opened = _metadata(os.fstat(fd))
                    if opened != expected:
                        fail("PROVISIONING_HISTORY_CHANGED")
                    if (not stat.S_ISREG(opened[2])
                            or opened[3] != os.geteuid()
                            or opened[5] != 1 or opened[2] & 0o077):
                        fail("STATE_FILE_NOT_PRIVATE")
                    chunks = []
                    remaining = opened[6]
                    while remaining:
                        tick()
                        amount = min(CHUNK_BYTES, remaining)
                        if total_read + amount > MAX_READ_BYTES:
                            fail("PROVISIONING_HISTORY_BYTE_LIMIT")
                        if read_calls >= MAX_READ_CALLS:
                            fail("PROVISIONING_HISTORY_READ_CALL_LIMIT")
                        read_calls += 1
                        chunk = os.read(fd, amount)
                        if not chunk:
                            fail("PROVISIONING_HISTORY_SHORT_READ")
                        chunks.append(chunk)
                        remaining -= len(chunk)
                        total_read += len(chunk)
                    raw = b"".join(chunks)
                    if (_metadata(os.fstat(fd)) != expected
                            or _metadata(os.stat(name, dir_fd=root_fd,
                                                 follow_symlinks=False)) != expected):
                        fail("PROVISIONING_HISTORY_CHANGED")
                finally:
                    os.close(fd)
                # A stable, lock-protected fstat size supplies the read extent.
                # No extra byte probe is hidden outside MAX_READ_BYTES.
                tick()
                value = json.loads(raw)
                if (not isinstance(value, dict) or value.get("schema") != 1
                        or journal.path(value.get("key")) != provision / name):
                    fail("PROVISIONING_JOURNAL_INVALID")
                if (value["key"] != current_key
                        and value.get("endpoint") == endpoint
                        and value.get("phase") == "kernel_unknown"):
                    conflicts += 1
                row = [name, len(raw), hashlib.sha256(raw).hexdigest(),
                       list(expected)]
                complete_rows.append(row)
                page_rows.append(row)
                page_bytes += len(raw)
                reads += 1
            pages.append({"ordinal": len(pages), "first_index": page_start,
                          "records": len(page_rows), "bytes": page_bytes,
                          "members_sha256": _digest(page_rows)})

        after = inventory()
        if (after != before
                or _metadata(os.fstat(root_fd)) != root_before
                or _metadata(os.stat(provision, follow_symlinks=False)) != root_before):
            fail("PROVISIONING_HISTORY_CHANGED")
        tick()
        if reads != len(selected) or total_read != planned_bytes:
            fail("PROVISIONING_HISTORY_INCOMPLETE")
        result = {
            "schema": PROFILE,
            "complete": True,
            "required_lock_protocol": "caller holds original exclusive bootstrap.lock",
            "entries": len(before), "records": reads, "read_bytes": total_read,
            "read_calls": read_calls,
            "page_limit": PAGE_RECORDS, "pages": pages,
            "namespace_metadata_sha256": _digest(before),
            "complete_members_sha256": _digest(complete_rows),
            "conflict_count": conflicts,
            "blocked": conflicts != 0,
            "limits": {"entries": MAX_ENTRIES, "records": MAX_RECORDS,
                       "record_bytes": MAX_RECORD_BYTES,
                       "read_bytes": MAX_READ_BYTES, "read_calls": MAX_READ_CALLS,
                       "work_ns": WORK_NS},
            "provider_calls": 0, "writes": 0,
        }
        tick()
        result["elapsed_ns"] = time.monotonic_ns() - started
        if result["elapsed_ns"] >= WORK_NS:
            fail("PROVISIONING_HISTORY_SCAN_DEADLINE")
        return result
    finally:
        os.close(root_fd)
