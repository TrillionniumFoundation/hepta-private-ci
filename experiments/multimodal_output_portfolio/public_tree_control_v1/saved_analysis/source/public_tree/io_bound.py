"""Bounded saved-file IO with create-only outputs and failure prefixes."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

from .config import INTERNAL_SECONDS, LIMITS


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate_json_key:" + key)
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite_json:" + x)))


def metadata(st):
    return {k[3:]: str(getattr(st, k)) for k in ("st_dev", "st_ino", "st_mode", "st_uid",
        "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")}


class Budget:
    def __init__(self):
        self.started = time.monotonic()
        self.counts = dict.fromkeys(LIMITS, 0)
        self.first_error, self.cleanup_errors, self.read_prefix = None, [], []

    def checkpoint(self):
        if self.first_error is not None:
            raise RuntimeError("absorbed_failure")
        if time.monotonic() - self.started >= INTERNAL_SECONDS:
            raise TimeoutError("absolute_analysis_deadline")

    def add(self, key, amount=1):
        self.checkpoint()
        if type(amount) is not int or amount < 0 or self.counts[key] + amount > LIMITS[key]:
            raise ValueError("budget_rejection:" + key)
        self.counts[key] += amount

    def fail(self, phase, error):
        row = {"phase": phase, "type": type(error).__name__, "message": str(error)[:2048]}
        if self.first_error is None:
            self.first_error = row
        return row

    def snapshot(self):
        return {"counts": dict(self.counts), "first_error": self.first_error,
            "cleanup_errors": list(self.cleanup_errors), "read_prefix": list(self.read_prefix),
            "elapsed_seconds": time.monotonic() - self.started}


def _read(path, expected, budget):
    path = Path(path)
    progress = {"path": str(path), "read_bytes": 0, "complete": False,
                "first_error": None, "phase": "lstat"}
    budget.read_prefix.append(progress)
    fd, primary, digest, parts = None, None, hashlib.sha256(), []
    try:
        budget.checkpoint()
        before = path.lstat()
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_size != expected["bytes"]):
            raise ValueError("input_file_metadata:" + str(path))
        budget.add("input_bytes", before.st_size)
        progress["metadata_before"] = metadata(before)
        progress["phase"] = "open"
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        if metadata(os.fstat(fd)) != metadata(before):
            raise ValueError("input_open_identity")
        while progress["read_bytes"] < before.st_size:
            budget.checkpoint()
            part = os.read(fd, min(65536, before.st_size - progress["read_bytes"]))
            if not part:
                raise ValueError("short_input")
            progress["read_bytes"] += len(part)
            digest.update(part)
            progress["sha256_prefix"] = digest.hexdigest()
            progress["phase"] = "read"
            parts.append(part)
        if os.read(fd, 1) or (expected["sha256"] is not None and digest.hexdigest() != expected["sha256"]):
            raise ValueError("input_pin")
        if metadata(os.fstat(fd)) != metadata(before) or metadata(path.lstat()) != metadata(before):
            raise ValueError("input_changed")
        progress["metadata_after"] = metadata(path.lstat())
        progress["phase"] = "close"
    except BaseException as error:
        primary = error
        progress["first_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                row = {"phase": "input_close", "path": str(path), "type": type(error).__name__, "message": str(error)[:1024]}
                budget.cleanup_errors.append(row)
                progress["cleanup_error"] = row
                if primary is None:
                    raise
    progress.update(complete=True, phase="complete")
    return b"".join(parts)


def read_pinned(path, expected, budget):
    if type(expected.get("sha256")) is not str or len(expected["sha256"]) != 64:
        raise ValueError("read_requires_frozen_sha256")
    return _read(path, expected, budget)


def observe_for_input_freeze(path, maximum, budget):
    """Only the metadata freezer may call this before actual pins exist."""
    size = Path(path).lstat().st_size
    if size <= 0 or size > maximum:
        raise ValueError("input_freezer_file_cap")
    return _read(path, {"bytes": size, "sha256": None}, budget)


class Writer:
    def __init__(self, root, budget):
        self.root, self.budget, self.files = Path(root), budget, []
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)

    def write(self, name, raw, failure=False):
        if type(name) is not str or "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError("output_name")
        key = "failure_output_bytes" if failure else "normal_output_bytes"
        if failure:
            if self.budget.counts[key] + len(raw) > LIMITS[key]:
                raise ValueError("failure_output_cap")
            self.budget.counts[key] += len(raw)
        else:
            self.budget.add(key, len(raw))
        row = {"name": name, "bytes": len(raw), "sha256": sha(raw),
            "written_bytes": 0, "complete": False, "first_error": None}
        self.files.append(row)
        fd, primary = None, None
        try:
            fd = os.open(self.root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            while row["written_bytes"] < len(raw):
                if not failure:
                    self.budget.checkpoint()
                part = raw[row["written_bytes"]:row["written_bytes"] + 65536]
                count = os.write(fd, part)
                if count <= 0:
                    raise OSError("short_output")
                row["written_bytes"] += count
            if os.fstat(fd).st_size != len(raw) or os.fstat(fd).st_nlink != 1:
                raise ValueError("output_file_metadata")
            os.fsync(fd)
        except BaseException as error:
            primary = error
            row["first_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
            raise
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    observed = {"phase": "output_close", "name": name, "type": type(error).__name__, "message": str(error)[:1024]}
                    row["cleanup_error"] = observed
                    self.budget.cleanup_errors.append(observed)
                    if primary is None:
                        row["first_error"] = observed
                        raise
        row["complete"] = True
        return dict(row)

    def json(self, name, value, failure=False, maximum=2097152):
        raw = canonical(value)
        if len(raw) > maximum:
            raise ValueError("json_output_cap:" + name)
        return self.write(name, raw, failure)
