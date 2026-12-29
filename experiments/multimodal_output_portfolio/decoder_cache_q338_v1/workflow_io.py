"""Bounded owner-local IO for the SOURCE_ONLY cache qualification workflow."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback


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
        raise ValueError("nonfinite JSON constant:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def metadata(st):
    names = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
             "st_size", "st_mtime_ns", "st_ctime_ns")
    return {name: str(getattr(st, name)) for name in names}


class OwnerIO:
    def __init__(self, root, report):
        self.root = Path(root)
        self.report = report
        self.started = time.monotonic()
        self.read_bytes = 0
        self.write_bytes = 0

    def checkpoint(self):
        if time.monotonic() - self.started >= 200:
            raise TimeoutError("outer observation/finalization deadline")

    def fail(self, phase, error, cleanup=False):
        row = {"phase": phase, "type": type(error).__name__, "message": str(error),
               "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
        if self.report["first_error"] is None and not cleanup:
            self.report["first_error"] = row
        else:
            self.report["cleanup_errors"].append(row)
        return row

    def read(self, path, maximum, expected=None, single_link=True, collect=True):
        path = Path(path)
        row = {"path": str(path), "read_bytes": 0, "complete": False,
               "closed": False, "first_error": None, "cleanup_errors": []}
        self.report["reads"].append(row)
        fd, primary, chunks = None, None, []
        digest = hashlib.sha256()
        try:
            self.checkpoint()
            before = path.lstat()
            if (not stat.S_ISREG(before.st_mode) or before.st_size > maximum
                    or (single_link and before.st_nlink != 1)):
                raise ValueError("regular input or byte cap: " + str(path))
            if expected is not None and before.st_size != expected["bytes"]:
                raise ValueError("input byte identity: " + str(path))
            row["metadata_before"] = metadata(before)
            if self.read_bytes + before.st_size > 128 * 1024**2:
                raise RuntimeError("outer read byte cap")
            self.read_bytes += before.st_size
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            if metadata(os.fstat(fd)) != metadata(before):
                raise ValueError("input replaced before open")
            while row["read_bytes"] < before.st_size:
                self.checkpoint()
                part = os.read(fd, min(65536, before.st_size - row["read_bytes"]))
                if not part:
                    raise ValueError("input short read")
                row["read_bytes"] += len(part)
                digest.update(part)
                if collect:
                    chunks.append(part)
            if os.read(fd, 1):
                raise ValueError("input grew")
            row.update(bytes=before.st_size, sha256=digest.hexdigest())
            if expected is not None and row["sha256"] != expected["sha256"]:
                raise ValueError("input SHA identity: " + str(path))
            if metadata(os.fstat(fd)) != metadata(before) or metadata(path.lstat()) != metadata(before):
                raise ValueError("input changed during read")
            row["metadata_after"] = metadata(before)
        except BaseException as error:
            primary = error
            row["first_error"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    row["closed"] = True
                except BaseException as error:
                    row["cleanup_errors"].append({"type": type(error).__name__, "message": str(error)})
                    if primary is None:
                        primary = error
                    else:
                        self.fail("read_close", error, cleanup=True)
        if primary is not None:
            raise primary
        row["complete"] = True
        identity = {key: row[key] for key in ("path", "bytes", "sha256", "metadata_after")}
        return b"".join(chunks) if collect else None, identity

    def write(self, name, raw, maximum, failure=False):
        if not isinstance(name, str) or "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError("flat owner output name")
        if len(raw) > maximum or self.write_bytes + len(raw) > 8 * 1024**2:
            raise ValueError("outer output byte cap")
        if not failure:
            self.checkpoint()
        self.write_bytes += len(raw)
        row = {"name": name, **pin(raw), "written_bytes": 0, "closed": False,
               "complete": False, "first_error": None, "cleanup_errors": []}
        self.report["writes"].append(row)
        fd, primary = None, None
        try:
            fd = os.open(self.root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            while row["written_bytes"] < len(raw):
                at = row["written_bytes"]
                size = os.write(fd, raw[at:at + 65536])
                if size <= 0:
                    raise OSError("short owner output")
                row["written_bytes"] += size
            os.fsync(fd)
            after = os.fstat(fd)
            if after.st_size != len(raw) or after.st_nlink != 1:
                raise ValueError("owner output metadata")
        except BaseException as error:
            primary = error
            row["first_error"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    row["closed"] = True
                except BaseException as error:
                    row["cleanup_errors"].append({"type": type(error).__name__, "message": str(error)})
                    if primary is None:
                        primary = error
                    else:
                        self.fail("write_close", error, cleanup=True)
        if primary is not None:
            raise primary
        row["complete"] = True
        return dict(row)

    def json(self, name, value, maximum=262144, failure=False):
        return self.write(name, canonical(value), maximum, failure)
