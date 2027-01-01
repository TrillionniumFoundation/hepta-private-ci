"""SOURCE_ONLY bounded private files and first-error-preserving native receipts."""
import hashlib
import json
import os
from pathlib import Path
import stat
import traceback

MIB = 1048576
MAX_SMALL = 4*MIB


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def issue(error):
    try:
        message = str(error)[:4096]
    except BaseException:
        message = "<message unavailable>"
    try:
        trace = "".join(traceback.format_exception(type(error), error,
                            error.__traceback__))[-16384:]
    except BaseException:
        trace = "<trace unavailable>"
    return dict(type=type(error).__name__, message=message, traceback=trace)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def meta(value):
    return {key: str(getattr(value, key)) for key in (
        "st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
        "st_size", "st_mtime_ns", "st_ctime_ns")}


def unique_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    def constant(value):
        raise ValueError("nonfinite JSON constant")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def plain_json(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False)+"\n").encode("ascii")


def direct(root, name):
    root = Path(root)
    need(type(name) is str and name and "/" not in name and
         name not in (".", "..") and "\0" not in name and len(name.encode()) <= 200,
         "bounded direct child name")
    return root/name


def checked_path(path):
    path = Path(path)
    need(path.is_absolute(), "absolute path")
    current = path.parent
    while True:
        need(not current.is_symlink() and current.is_dir(), "ordinary existing path parents")
        if current.parent == current:
            break
        current = current.parent
    return path


def close_fd(fd, row, primary, label):
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            row.setdefault("secondary_errors", []).append(dict(stage=label, error=issue(error)))
            if primary is None:
                primary = error
            else:
                try:
                    primary.add_note(label+": "+repr(error))
                except BaseException:
                    pass
    return primary


def sync_directory(path, row):
    fd = None
    primary = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        os.fsync(fd)
        row["directory_synced"] = True
    except BaseException as error:
        primary = error
    finally:
        primary = close_fd(fd, row, primary, "directory close")
    if primary is not None:
        raise primary


def mkdir_new(path, row):
    path = checked_path(path)
    row.update(path=str(path), status="CREATING", directory_synced=False, parent_synced=False)
    try:
        os.mkdir(path, 0o700)
        row["created"] = True
        info = path.lstat()
        need(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o700
             and info.st_uid == os.getuid(), "private owned directory")
        sync_directory(path, row)
        parent_row = {}
        row["parent_sync"] = parent_row
        sync_directory(path.parent, parent_row)
        row.update(parent_synced=True, status="COMPLETE", metadata=meta(info))
    except BaseException as error:
        row.update(status="FAILED", first_error=issue(error))
        raise


def exact_write(fd, raw, row):
    offset = 0
    while offset < len(raw):
        count = os.write(fd, raw[offset:offset+65536])
        need(type(count) is int and 0 < count <= min(65536, len(raw)-offset),
             "exact write progress")
        offset += count
        row["bytes_written"] = row.get("bytes_written", 0) + count


def write_new(path, raw, row, cap=MAX_SMALL):
    need(type(raw) is bytes and len(raw) <= cap, "bounded original byte write")
    path = checked_path(path)
    row.update(path=str(path), expected=pin(raw), status="OPENING",
               bytes_written=0, file_synced=False, directory_synced=False)
    fd = None
    primary = None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        row["status"] = "WRITING"
        exact_write(fd, raw, row)
        os.fsync(fd)
        row["file_synced"] = True
        sync_directory(path.parent, row)
    except BaseException as error:
        primary = error
        row["first_error"] = issue(error)
    finally:
        primary = close_fd(fd, row, primary, "file close")
        row["status"] = "COMPLETE" if primary is None else "FAILED"
    if primary is not None:
        raise primary
    return dict(path=str(path), **pin(raw))


def write_json(path, value, row, cap=MAX_SMALL):
    return write_new(path, plain_json(value), row, cap)


def read_exact(path, expected, row, cap=8*MIB, copy_to=None):
    """Retain observed identity and optional original bytes before expected-pin checks."""
    path = checked_path(path)
    row.update(path=str(path), expected=None if expected is None else dict(expected), status="OPENING",
               bytes_read=0, secondary_errors=[])
    fd = None
    primary = None
    raw = None
    try:
        first = path.lstat()
        row["metadata_before"] = meta(first)
        need(stat.S_ISREG(first.st_mode) and not path.is_symlink()
             and 0 <= first.st_size <= cap, "bounded ordinary input")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        opened = os.fstat(fd)
        row["metadata_opened"] = meta(opened)
        need(meta(opened) == meta(first), "input opened identity")
        pieces = []
        left = cap+1
        while left:
            chunk = os.read(fd, min(left, 65536))
            if not chunk:
                break
            pieces.append(chunk)
            row["bytes_read"] += len(chunk)
            left -= len(chunk)
        raw = b"".join(pieces)
        row["observed"] = pin(raw)
        row["metadata_after"] = meta(os.fstat(fd))
        row["path_after"] = meta(path.lstat())
        if copy_to is not None:
            row["retained_copy"] = {}
            write_new(copy_to, raw, row["retained_copy"], cap)
        need(len(raw) == first.st_size and len(raw) <= cap
             and (expected is None or row["observed"] == expected),
             "complete original file pin")
        need(row["metadata_before"] == row["metadata_opened"] == row["metadata_after"]
             == row["path_after"], "file identity unchanged while reading; atime excluded")
    except BaseException as error:
        primary = error
        row["first_error"] = issue(error)
    finally:
        primary = close_fd(fd, row, primary, "input close")
        row["status"] = "COMPLETE" if primary is None else "FAILED"
    if primary is not None:
        raise primary
    return raw


def snapshot(entries, rows, copy_root=None):
    """Complete successful and failed observed prefixes; first failure remains primary."""
    first = None
    data = {}
    for name, item in entries.items():
        row = rows[name] = {}
        try:
            copy_to = None if copy_root is None else direct(copy_root, name)
            data[name] = read_exact(item["path"], item["pin"], row,
                                   item.get("cap", 8*MIB), copy_to)
        except BaseException as error:
            if first is None:
                first = error
    if first is not None:
        raise first
    return data


def unchanged(before, after):
    need(set(before) == set(after), "complete before/after inventory")
    for name in before:
        a, b = before[name], after[name]
        need(a["status"] == b["status"] == "COMPLETE" and
             a["observed"] == b["observed"] and a["metadata_before"] == b["metadata_before"],
             "same bytes and metadata before/after: "+name)


def stdout_json(value):
    raw = plain_json(value)
    need(len(raw) <= 65536, "bounded terminal summary")
    row = {"bytes_written": 0}
    exact_write(1, raw, row)
    return row
