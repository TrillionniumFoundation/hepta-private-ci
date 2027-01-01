"""Bounded ZIP_STORED retention of unchanged physical4 JSON replies.
Called by an owning outer only after terminal/wait4 evidence. No child launch,
science, reply decoding, input discovery, network, retries, deletion or publish.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import zipfile

MIB = 1 << 20
ARCHIVE_CAP = 30 * MIB
MANIFEST_CAP = 131072
FILE_CAPS = {
    "COMMON.json": 4*MIB, "MERGED.json": 8*MIB,
    "EXECUTION_FREEZE.json": 65536,
    "INTENT.json": 16384, "TRACE.json": MIB-65536-16384, "STATUS.json": 65536,
    "INPUT__AFFINE_INPUT_V1.json": 86463,
    "INPUT__SCHUR_WITNESS.private.json": 2778927,
    "INPUT__SCHUR_SUMMARY.json": 8293,
    "INPUT__OUTER_RUN_RECEIPT.json": 6414,
    "child.stdout": 65536, "child.stderr": 65536,
}
for _i in range(4):
    FILE_CAPS["PACKET_%d.json" % _i] = 32768
    FILE_CAPS["REPLY_%d.json" % _i] = 3*MIB
    FILE_CAPS["REPLY_%d.bound_failed.json" % _i] = 8*MIB
SOURCE_NAMES = {
    "physical_replay.py", "affine_actual_spec.py", "raw_replay_once.py",
    "raw_archive.py", "ORIGINAL_SOURCE_FREEZE_V1.json", "FIXED_WITNESS_CAPACITY_V1.json",
}
for _name in SOURCE_NAMES:
    FILE_CAPS["SOURCE__" + _name] = 65536


class Rejected(Exception):
    pass


def need(ok, code):
    if not ok:
        raise Rejected(code)


def add(t, key, n=1):
    t[key] = t.get(key, 0) + n


def same(a, b):
    return (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns) == (
        b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns, b.st_ctime_ns)


def info(name, size):
    item = zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0))
    item.create_system = 3
    item.external_attr = (stat.S_IFREG | 0o600) << 16
    item.compress_type = zipfile.ZIP_STORED
    item.file_size = size
    return item


def pack_terminal(directory, archive_path, terminal, trace=None):
    """Return identities only after the complete archive is closed and hashed.
    terminal is a caller assertion checked structurally, not an OS wait oracle.
    On failure keep any created archive unmodified and leave partial trace.
    """
    need(trace is None or type(trace) is dict and not trace, "EMPTY_TRACE")
    t = {} if trace is None else trace
    t.update(schema="pft.physical4.raw-archive.v1", status="entered", members={})
    try:
        need(type(terminal) is dict and set(terminal) ==
             {"confirmed", "raw_wait_status", "returncode"}
             and terminal["confirmed"] is True
             and type(terminal["raw_wait_status"]) is int
             and 0 <= terminal["raw_wait_status"] <= 65535
             and type(terminal["returncode"]) is int
             and os.waitstatus_to_exitcode(terminal["raw_wait_status"]) == terminal["returncode"],
             "TERMINAL_REQUIRED")
        directory, archive_path = Path(directory), Path(archive_path)
        need(directory.is_dir() and not directory.is_symlink(), "DIRECTORY")
        names = sorted(x.name for x in directory.iterdir())
        need(all(name in FILE_CAPS and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", name)
                 for name in names) and len(names) + 1 <= 32, "ROSTER")
        backup = [name for name in names if name.endswith(".bound_failed.json")]
        need(len(backup) <= 1 and not (backup and "MERGED.json" in names), "FAILURE_PHASE_ROSTER")
        stats = {}
        for name in names:
            add(t, "stat_attempted")
            st = os.stat(directory / name, follow_symlinks=False)
            add(t, "stat_returned")
            need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1
                 and 0 <= st.st_size <= FILE_CAPS[name], "REGULAR_SIZE")
            stats[name] = st
        source_total = sum(stats[name].st_size for name in names
                           if name.startswith("SOURCE__") or name == "EXECUTION_FREEZE.json")
        need(source_total <= 131072, "SOURCE_TOTAL")
        size_sum = sum(st.st_size for st in stats.values())
        # Includes worst-sized final manifest and all ZIP local/central headers.
        need(size_sum + MANIFEST_CAP + 16384 <= ARCHIVE_CAP, "ARCHIVE_PREBOUND")
        add(t, "archive_open_attempted")
        fd = os.open(archive_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        add(t, "archive_open_returned")
        try:
            handle = os.fdopen(fd, "wb")
        except BaseException:
            os.close(fd)
            raise
        with handle:
            with zipfile.ZipFile(handle, "w", compression=zipfile.ZIP_STORED,
                                 allowZip64=False) as archive:
                for name in names:
                    record = {"read_attempted": True, "read_closed": False,
                              "zip_member_closed": False}
                    t["members"][name] = record
                    add(t, "input_open_attempted")
                    source_fd = os.open(directory / name, os.O_RDONLY | os.O_NOFOLLOW)
                    add(t, "input_open_returned")
                    try:
                        st0 = os.fstat(source_fd)
                        need(same(st0, stats[name]) and stat.S_ISREG(st0.st_mode)
                             and st0.st_nlink == 1, "OPEN_IDENTITY")
                        source = os.fdopen(source_fd, "rb")
                    except BaseException:
                        os.close(source_fd)
                        raise
                    with source:
                        h, count = hashlib.sha256(), 0
                        with archive.open(info(name, st0.st_size), "w", force_zip64=False) as sink:
                            while True:
                                add(t, "read_attempted")
                                raw = source.read(min(65536, st0.st_size-count+1))
                                add(t, "read_returned"); add(t, "read_returned_bytes", len(raw))
                                if not raw:
                                    break
                                count += len(raw)
                                need(count <= st0.st_size, "INPUT_GROWTH")
                                add(t, "sha_attempted")
                                h.update(raw)
                                add(t, "sha_returned"); add(t, "sha_returned_bytes", len(raw))
                                add(t, "zip_write_attempted")
                                wrote = sink.write(raw)
                                add(t, "zip_write_returned"); add(t, "zip_write_returned_bytes", wrote)
                                need(wrote == len(raw), "ZIP_WRITE")
                            need(count == st0.st_size and same(os.fstat(source.fileno()), st0),
                                 "INPUT_CHANGED")
                        record["zip_member_closed"] = True
                    record.update(read_closed=True, bytes=count, sha256=h.hexdigest())
                manifest = {"schema": "pft.physical4.raw-archive-manifest.v1",
                            "terminal_assertion": terminal, "members": t["members"],
                            "all_reply_files_are_original_json_bytes": True,
                            "manifest_self_identity_external": True,
                            "partial_files_are_not_success": True}
                raw = (json.dumps(manifest, sort_keys=True, separators=(",", ":"),
                                  ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
                need(len(raw) <= MANIFEST_CAP, "MANIFEST_CAP")
                add(t, "manifest_write_attempted")
                archive.writestr(info("ARTIFACT_MANIFEST.json", len(raw)), raw)
                add(t, "manifest_write_returned"); add(t, "manifest_write_returned_bytes", len(raw))
                t["manifest"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            handle.flush(); os.fsync(handle.fileno())
        t["archive_closed"] = True
        need(os.stat(archive_path, follow_symlinks=False).st_size <= ARCHIVE_CAP, "ARCHIVE_FINAL_CAP")
        add(t, "archive_hash_open_attempted")
        fd = os.open(archive_path, os.O_RDONLY | os.O_NOFOLLOW)
        add(t, "archive_hash_open_returned")
        try:
            source = os.fdopen(fd, "rb")
        except BaseException:
            os.close(fd)
            raise
        with source:
            before = os.fstat(source.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "ARCHIVE_REGULAR")
            h, count = hashlib.sha256(), 0
            while True:
                add(t, "archive_hash_read_attempted")
                raw = source.read(65536)
                add(t, "archive_hash_read_returned"); add(t, "archive_hash_read_bytes", len(raw))
                if not raw:
                    break
                count += len(raw); need(count <= ARCHIVE_CAP, "ARCHIVE_HASH_CAP")
                h.update(raw)
            need(count == before.st_size and same(os.fstat(source.fileno()), before),
                 "ARCHIVE_CHANGED")
        t["result"] = {"bytes": count, "sha256": h.hexdigest()}
        t["status"] = "completed"
        return t["result"]
    except BaseException as exc:
        t.update(status="failed", error_type=type(exc).__name__[:80],
                 error_code=str(exc) if isinstance(exc, Rejected) else "ORDINARY_EXCEPTION")
        raise
