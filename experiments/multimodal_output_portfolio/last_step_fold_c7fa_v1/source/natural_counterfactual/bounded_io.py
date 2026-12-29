"""Bounded immutable reads and create-only reports."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

from .config import LIMITS, SECONDS


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key] = value
        return out
    def reject(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def metadata(st):
    return {key: str(value) for key, value in {
        "dev": st.st_dev, "ino": st.st_ino, "mode": st.st_mode,
        "uid": st.st_uid, "gid": st.st_gid, "nlink": st.st_nlink,
        "size": st.st_size, "mtime_ns": st.st_mtime_ns,
        "ctime_ns": st.st_ctime_ns}.items()}


class Work:
    def __init__(self):
        self.start = time.monotonic()
        self.counts = {key: 0 for key in LIMITS}
        self.first_error = None
        self.cleanup_errors = []
        self.reads, self.writes = [], []

    def check(self):
        if self.first_error is not None:
            raise RuntimeError("analysis already failed")
        if time.monotonic() - self.start > SECONDS:
            raise TimeoutError("analysis absolute deadline")

    def charge(self, key, amount=1):
        self.check()
        if amount < 0 or self.counts[key] + amount > LIMITS[key]:
            raise RuntimeError("analysis work cap: " + key)
        self.counts[key] += amount

    def failure(self, phase, error, cleanup=False):
        row = {"phase": phase, "type": type(error).__name__,
               "message": str(error)[:2048]}
        if self.first_error is None and not cleanup:
            self.first_error = row
        else:
            self.cleanup_errors.append(row)
        return row

    def report(self):
        return {"counts": dict(self.counts), "limits": LIMITS,
                "elapsed_seconds": time.monotonic() - self.start,
                "first_error": self.first_error,
                "cleanup_errors": list(self.cleanup_errors),
                "reads": list(self.reads), "writes": list(self.writes),
                "model_forwards": 0, "model_backwards": 0,
                "training_entries": 0, "native_episode_account": False}


def flat_name(name):
    if not isinstance(name, str) or not name or name in (".", ".."):
        raise ValueError("empty or special filename")
    if "/" in name or "\\" in name:
        raise ValueError("filename must be flat")
    return name


def read_pinned(path, expected, work, maximum):
    path = Path(path)
    count, pin = expected["bytes"], expected["sha256"]
    if type(count) is not int or not 0 <= count <= maximum:
        raise ValueError("input bytes cap")
    if not isinstance(pin, str) or len(pin) != 64 or any(
            ch not in "0123456789abcdef" for ch in pin):
        raise ValueError("input SHA256 syntax")
    row = {"path": str(path), "expected": {"bytes": count, "sha256": pin},
           "read_bytes": 0, "closed": False, "complete": False,
           "first_error": None, "cleanup_error": None}
    work.reads.append(row)
    fd, primary, raw = None, None, bytearray()
    try:
        before = os.lstat(path)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("input regular single-link requirement")
        if before.st_size != count:
            raise ValueError("input length")
        row["metadata_before"] = metadata(before)
        work.charge("input_bytes", count)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        if metadata(os.fstat(fd)) != metadata(before):
            raise ValueError("opened input identity")
        while len(raw) < count:
            work.check()
            part = os.read(fd, min(65536, count - len(raw)))
            row["read_bytes"] += len(part)
            if not part:
                raise ValueError("input short read")
            raw.extend(part)
        extra = os.read(fd, 1)
        row["read_bytes"] += len(extra)
        if extra:
            raise ValueError("input grew")
        row["sha256"] = sha(raw)
        if row["sha256"] != pin:
            raise ValueError("input SHA256")
        if metadata(os.fstat(fd)) != metadata(before) or metadata(os.lstat(path)) != metadata(before):
            raise ValueError("input changed")
        row["metadata_after"] = metadata(before)
    except BaseException as error:
        primary = error
        row["first_error"] = type(error).__name__ + ": " + str(error)
    finally:
        if fd is not None:
            try:
                os.close(fd)
                row["closed"] = True
            except BaseException as error:
                row["cleanup_error"] = type(error).__name__ + ": " + str(error)
                if primary is None:
                    primary = error
                    row["first_error"] = row["cleanup_error"]
                else:
                    work.failure("read_close", error, cleanup=True)
    if primary is not None:
        raise primary
    row["complete"] = True
    return bytes(raw)


def write_new(directory, name, value, work, failure=False):
    name = flat_name(name)
    raw = canonical(value)
    if len(raw) > 512000:
        raise ValueError("report cap")
    if failure:
        if work.counts["output_bytes"] + len(raw) > LIMITS["output_bytes"]:
            raise ValueError("failure report reserve exhausted")
        work.counts["output_bytes"] += len(raw)
    else:
        work.charge("output_bytes", len(raw))
    row = {"name": name, "bytes": len(raw), "sha256": sha(raw),
           "written_bytes": 0, "closed": False, "complete": False,
           "first_error": None, "cleanup_error": None}
    work.writes.append(row)
    fd, primary = None, None
    try:
        fd = os.open(Path(directory) / name, os.O_WRONLY | os.O_CREAT |
                     os.O_EXCL | os.O_NOFOLLOW, 0o600)
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            if count <= 0:
                raise OSError("short report write")
            row["written_bytes"] += count
            view = view[count:]
        os.fsync(fd)
    except BaseException as error:
        primary = error
        row["first_error"] = type(error).__name__ + ": " + str(error)
    finally:
        if fd is not None:
            try:
                os.close(fd)
                row["closed"] = True
            except BaseException as error:
                row["cleanup_error"] = type(error).__name__ + ": " + str(error)
                if primary is None:
                    primary = error
                else:
                    work.failure("write_close", error, cleanup=True)
    if primary is not None:
        raise primary
    row["complete"] = True
    return dict(row)
