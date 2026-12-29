"""Bounded reads and create-only writes, with primary and cleanup errors separate."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
from time import monotonic

from interval_config import (MAX_OUTPUT_BYTES, MAX_OUTPUT_FILE_BYTES,
                             MAX_READ_BYTES, MAX_READ_FILE_BYTES, OUTPUTS)


def clean(value):
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"nonfinite_float": value.hex()}
    if type(value) in (list, tuple):
        return [clean(v) for v in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError("evidence keys must be strings")
        return {k: clean(v) for k, v in value.items()}
    raise TypeError("unsupported evidence object: " + type(value).__name__)


def error_info(error):
    try:
        message = str(error)
    except BaseException:
        message = "<exception message unavailable>"
    return {"type": type(error).__name__, "message": message}


def metadata(value):
    return {name: str(getattr(value, "st_" + name)) for name in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size",
             "mtime_ns", "ctime_ns")}


def no_duplicates(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("duplicate JSON key: " + key)
        output[key] = value
    return output


def reject_constant(value):
    raise ValueError("nonfinite JSON literal: " + value)


class Evidence:
    def __init__(self, destination):
        self.destination = Path(destination)
        self.destination.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.first_error = None
        self.errors, self.cleanup_errors, self.reads, self.writes = [], [], [], []
        self.read_bytes = self.requested_write_bytes = self.written_bytes = 0
        self.successful_fsyncs = self.successful_closes = 0

    def error(self, where, error):
        row = {"where": where, **error_info(error), "diagnostics": None}
        self.errors.append(row)
        if self.first_error is None:
            self.first_error = row
        try:
            row["diagnostics"] = clean(getattr(error, "diagnostics", None))
        except BaseException as later:
            self.cleanup_errors.append({"where": where + ":diagnostics", **error_info(later)})
        return row

    def close(self, fd, where, primary):
        try:
            os.close(fd)
            self.successful_closes += 1
        except BaseException as later:
            self.cleanup_errors.append({"where": where + ":close", **error_info(later)})
            if primary is None:
                primary = later
        return primary

    def read(self, path, expected, deadline):
        path = Path(path)
        row = {"path": str(path), "expected": expected, "complete": False,
               "actual_read_bytes": 0, "first_error": None}
        self.reads.append(row)
        fd, primary, parts = None, None, []
        try:
            if monotonic() >= deadline:
                raise TimeoutError("main scientific deadline before input read")
            before = path.lstat()
            row["before"] = metadata(before)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_size > MAX_READ_FILE_BYTES
                    or before.st_size != expected["bytes"]):
                raise ValueError("bounded single-link exact input required")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            if metadata(os.fstat(fd)) != row["before"]:
                raise ValueError("input open identity changed")
            while True:
                if monotonic() >= deadline:
                    raise TimeoutError("main scientific deadline during input read")
                part = os.read(fd, min(65536, before.st_size + 1 - row["actual_read_bytes"]))
                self.read_bytes += len(part)
                row["actual_read_bytes"] += len(part)
                if self.read_bytes > MAX_READ_BYTES or row["actual_read_bytes"] > before.st_size:
                    raise RuntimeError("bounded input byte limit")
                if not part:
                    break
                parts.append(part)
            row["after"] = metadata(os.fstat(fd))
            if row["after"] != row["before"] or metadata(path.lstat()) != row["before"]:
                raise ValueError("input identity changed during read")
            data = b"".join(parts)
            row["sha256"] = hashlib.sha256(data).hexdigest()
            if len(data) != expected["bytes"] or row["sha256"] != expected["sha256"]:
                raise ValueError("complete input pin mismatch")
        except BaseException as error:
            primary = error
            row["first_error"] = error_info(error)
        finally:
            if fd is not None:
                primary = self.close(fd, "read:" + str(path), primary)
        if primary is not None:
            row["first_error"] = row["first_error"] or error_info(primary)
            raise primary
        row["complete"] = True
        return data

    def read_json(self, path, expected, deadline):
        return json.loads(self.read(path, expected, deadline).decode("utf-8"),
                          object_pairs_hook=no_duplicates, parse_constant=reject_constant)

    def write(self, name, value):
        if name not in OUTPUTS:
            raise ValueError("output outside frozen allowlist")
        data = (json.dumps(clean(value), sort_keys=True, indent=2,
                           allow_nan=False) + "\n").encode("utf-8")
        self.requested_write_bytes += len(data)
        row = {"path": name, "requested_bytes": len(data), "written_bytes": 0,
               "complete": False, "first_error": None}
        self.writes.append(row)
        if len(data) > MAX_OUTPUT_FILE_BYTES or self.written_bytes + len(data) > MAX_OUTPUT_BYTES:
            raise RuntimeError("evidence output byte limit")
        fd, primary = None, None
        try:
            fd = os.open(self.destination / name,
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            while row["written_bytes"] < len(data):
                size = os.write(fd, data[row["written_bytes"]:])
                if size <= 0:
                    raise OSError("nonpositive evidence write")
                row["written_bytes"] += size
                self.written_bytes += size
            os.fsync(fd)
            self.successful_fsyncs += 1
        except BaseException as error:
            primary = error
            row["first_error"] = error_info(error)
        finally:
            if fd is not None:
                primary = self.close(fd, "write:" + name, primary)
        if primary is not None:
            row["first_error"] = row["first_error"] or error_info(primary)
            raise primary
        row.update(complete=True, sha256=hashlib.sha256(data).hexdigest())

    def report(self):
        return {"first_error": self.first_error, "errors": self.errors,
                "cleanup_errors": self.cleanup_errors,
                "read_bytes": self.read_bytes,
                "requested_write_bytes": self.requested_write_bytes,
                "written_bytes": self.written_bytes,
                "successful_fsyncs": self.successful_fsyncs,
                "successful_closes": self.successful_closes,
                "reads": self.reads, "writes": self.writes}
