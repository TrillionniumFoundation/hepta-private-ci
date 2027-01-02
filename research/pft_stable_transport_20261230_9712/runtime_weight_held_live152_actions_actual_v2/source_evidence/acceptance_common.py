"""Bounded byte custody for this one held acceptance package; no model imports."""
import hashlib
import json
import os
from pathlib import Path
import stat
import traceback


def need(ok, code):
    if not ok:
        raise RuntimeError(code)


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii") + b"\n"


def loads(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "DUPLICATE_JSON_KEY")
            out[k] = v
        return out
    def nonfinite(value):
        raise ValueError("NONFINITE_JSON:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def directory(value):
    p = Path(value)
    need(p.is_absolute() and p.resolve(strict=True) == p, "CANONICAL_DIRECTORY")
    s = p.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid() and
         not s.st_mode & 0o022, "OWNED_DIRECTORY")
    return p


def read_exact(path, expected=None, cap=64 << 20, io=None, system=False):
    p = Path(path)
    need(p.is_absolute() and p.resolve(strict=True) == p, "CANONICAL_FILE")
    before = p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         before.st_uid in ((0, os.geteuid()) if system else (os.geteuid(),)) and
         not before.st_mode & 0o022 and 0 <= before.st_size <= cap,
         "REGULAR_FILE_IDENTITY")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    if io is not None:
        io["read_open_returned"] = io.get("read_open_returned", 0) + 1
    try:
        initial = os.fstat(fd)
        chunks, total = [], 0
        while True:
            b = os.read(fd, min(65536, cap + 1 - total))
            if io is not None:
                io["read_calls_returned"] = io.get("read_calls_returned", 0) + 1
                io["read_bytes_returned"] = io.get("read_bytes_returned", 0) + len(b)
            total += len(b)
            need(total <= cap, "READ_CAP")
            if not b:
                break
            chunks.append(b)
        final = os.fstat(fd)
    finally:
        os.close(fd)
    need(stamp(before) == stamp(initial) == stamp(final) == stamp(p.lstat()),
         "FILE_CHANGED_DURING_READ")
    raw = b"".join(chunks)
    need(len(raw) == before.st_size, "READ_SIZE")
    if expected is not None:
        need(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "FILE_SHA256")
    return raw


def create_bytes(path, raw, cap, io=None):
    need(type(raw) is bytes and len(raw) <= cap, "WRITE_CAP")
    p = Path(path)
    directory(p.parent)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                 0o600)
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:])
            if io is not None:
                io["write_calls_returned"] = io.get("write_calls_returned", 0) + 1
                io["write_bytes_returned"] = io.get("write_bytes_returned", 0) + n
            need(n > 0, "SHORT_WRITE")
            offset += n
        os.fsync(fd)
        if io is not None:
            io["file_fsync_returned"] = io.get("file_fsync_returned", 0) + 1
    finally:
        os.close(fd)
    fd = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"path": str(p), **pin(raw)}


def create_json(path, value, cap, io=None):
    return create_bytes(path, encoded(value), cap, io)


def error(error, stage):
    return {"stage": stage, "type": type(error).__name__,
            "message": str(error)[:8192], "message_truncated": len(str(error)) > 8192,
            "errno": getattr(error, "errno", None),
            "filename": str(error.filename) if getattr(error, "filename", None) else None,
            "traceback": traceback.format_exc()[:32768]}


def tree_inventory(root, cap, io, full=False, max_files=8192):
    """Three whole retries only for an enumerated entry disappearing mid-scan.

    The root missing, permission failures, symlinks, changing full-file reads,
    and every other error remain failures. A partial count is never returned.
    """
    root = directory(root)
    for attempt in range(3):
        total, rows, vanished = 0, [], None
        io["inventory_scans_attempted"] = io.get("inventory_scans_attempted", 0) + 1
        stack = [root]
        while stack and vanished is None:
            d = stack.pop()
            try:
                entries = sorted(os.scandir(d), key=lambda x: x.name)
            except FileNotFoundError as exc:
                if d == root:
                    raise
                vanished = exc
                break
            for e in entries:
                p = Path(e.path)
                try:
                    s = e.stat(follow_symlinks=False)
                except FileNotFoundError as exc:
                    vanished = exc
                    break
                need(s.st_uid == os.geteuid() and not s.st_mode & 0o022,
                     "INVENTORY_OWNERSHIP")
                if stat.S_ISDIR(s.st_mode):
                    stack.append(p)
                else:
                    need(stat.S_ISREG(s.st_mode) and (not full or s.st_nlink == 1),
                         "INVENTORY_REGULAR_FILE")
                    total += s.st_size
                    need(total <= cap and len(rows) < max_files, "OUTPUT_TREE_CAP")
                    row = {"path": p.relative_to(root).as_posix(), "bytes": s.st_size}
                    if full:
                        raw = read_exact(p, cap=cap, io=io)
                        row.update(pin(raw))
                    rows.append(row)
        if vanished is None:
            io["inventory_scans_returned"] = io.get("inventory_scans_returned", 0) + 1
            return {"complete": True, "bytes": total, "files": sorted(rows, key=lambda x:x["path"])}
        record = {"attempt": attempt + 1, "errno": vanished.errno,
                  "filename": str(vanished.filename), "discarded_partial_bytes": total}
        io.setdefault("enumerated_entry_disappearances", []).append(record)
    raise RuntimeError("ENUMERATED_ENTRY_RACE_EXHAUSTED")
