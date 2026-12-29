"""Private create-only outputs and bounded observations; no process launch."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

from .config import INTERNAL_SECONDS, LIMITS


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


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
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def metadata(st):
    return tuple(getattr(st, k) for k in ("st_dev", "st_ino", "st_mode", "st_uid",
                 "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


class Budget:
    def __init__(self):
        self.started = time.monotonic()
        self.counts = {key: 0 for key in LIMITS}
        self.first_error = None
        self.cleanup_errors = []

    def checkpoint(self):
        if self.first_error is not None:
            raise RuntimeError("absorbed_failure")
        if time.monotonic() - self.started > INTERNAL_SECONDS:
            raise TimeoutError("absolute_internal_deadline")

    def add(self, key, amount):
        self.checkpoint()
        if type(amount) is not int or amount < 0:
            raise ValueError("invalid_charge")
        candidate = self.counts[key] + amount
        if candidate > LIMITS[key]:
            raise RuntimeError("budget_rejection:" + key)
        self.counts[key] = candidate

    def fail(self, phase, error):
        observed = {"phase": phase, "type": type(error).__name__, "message": str(error)[:2048]}
        if self.first_error is None:
            self.first_error = observed
        return observed

    def snapshot(self):
        return {"counts": dict(self.counts), "first_error": self.first_error,
                "cleanup_errors": list(self.cleanup_errors),
                "elapsed_seconds": time.monotonic() - self.started}


def read_pinned(path, expected, budget):
    path = Path(path)
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size != expected["bytes"]:
        raise ValueError("input_file_metadata:" + str(path))
    budget.add("input_bytes", st.st_size)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        if metadata(os.fstat(fd)) != metadata(st):
            raise ValueError("input_replaced")
        pieces, count = [], 0
        while count < st.st_size:
            budget.checkpoint()
            part = os.read(fd, min(65536, st.st_size - count))
            if not part:
                raise ValueError("short_input")
            pieces.append(part)
            count += len(part)
        raw = b"".join(pieces)
        if os.read(fd, 1) or sha(raw) != expected["sha256"]:
            raise ValueError("input_pin")
        if metadata(os.fstat(fd)) != metadata(st) or metadata(path.lstat()) != metadata(st):
            raise ValueError("input_changed")
        return raw
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            budget.cleanup_errors.append({"phase": "input_close", "type": type(error).__name__, "message": str(error)[:1024]})
            if primary is None:
                raise


class Writer:
    def __init__(self, root, budget):
        self.root, self.budget = Path(root), budget
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.files = []

    def write(self, name, raw, failure=False):
        if type(name) is not str or "/" in name or name in ("", ".", ".."):
            raise ValueError("output_name")
        key = "failure_output_bytes" if failure else "normal_output_bytes"
        if failure:
            # Reserved finalization capacity remains available after first failure.
            total = self.budget.counts[key] + len(raw)
            if total > LIMITS[key]:
                raise RuntimeError("failure_output_cap")
            self.budget.counts[key] = total
        else:
            self.budget.add(key, len(raw))
        path = self.root / name
        row = {"name": name, "bytes": len(raw), "sha256": sha(raw),
               "complete": False, "written_bytes": 0, "first_error": None}
        self.files.append(row)
        fd, primary = None, None
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            while row["written_bytes"] < len(raw):
                if not failure:
                    self.budget.checkpoint()
                start = row["written_bytes"]
                written = os.write(fd, raw[start:start + 65536])
                if written <= 0:
                    raise OSError("short_output")
                row["written_bytes"] += written
            st = os.fstat(fd)
            if st.st_size != len(raw) or st.st_nlink != 1:
                raise OSError("output_metadata")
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
                    self.budget.cleanup_errors.append(observed)
                    row["cleanup_error"] = observed
                    if primary is None:
                        row["first_error"] = observed
                        raise
        row["complete"] = True
        return dict(row)

    def json(self, name, value, failure=False, maximum=512000):
        raw = canonical(value) + b"\n"
        if len(raw) > maximum:
            raise ValueError("json_output_cap:" + name)
        return self.write(name, raw, failure)
