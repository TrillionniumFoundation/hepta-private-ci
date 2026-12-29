"""Create-only bounded evidence with primary errors separate from cleanup errors."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback
from protocol import (canonical, pin, FINAL_SECONDS, MAX_ARTIFACT_BYTES,
                      MAX_SINGLE_FILE_BYTES, MAX_READ_BYTES, MAX_FILES, TRACE_LIMIT)


def metadata(value):
    return {name: str(getattr(value, "st_" + name)) for name in
            ("dev", "ino", "mode", "nlink", "uid", "gid", "size", "mtime_ns", "ctime_ns")}


def error_record(error, where):
    return {"where": where, "type": type(error).__name__, "message": str(error),
            "traceback": "".join(traceback.format_exception(type(error), error,
                                                            error.__traceback__))}


class Evidence:
    def __init__(self, root, started, first_error_callback=None):
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        self.started = started
        self.first_error_callback = first_error_callback
        self.files = {}
        self.attempts = []
        self.cleanup = []
        self.first = None
        self.first_record = None
        self.late_errors = []
        self.error_recording_incomplete = False
        self.cleanup_recording_incomplete = False
        self.write_reserved = 0
        self.write_completed = 0
        self.read_completed = 0
        self.trace_sequence = 0
        self.trace_bytes = 0
        self.trace_hash = hashlib.sha256()
        self.trace_created = False

    def record_error(self, error, where):
        first = self.first is None
        if first:
            self.first = error
        if self.first_error_callback is not None:
            try:
                self.first_error_callback(error, where)
            except BaseException as callback_error:
                self.error_recording_incomplete = True
                try:
                    self.late_errors.append({
                        "where": where + ":first-error-callback",
                        "type": type(callback_error).__name__,
                        "message": "callback failed; original object remains authoritative"})
                except BaseException:
                    pass
        try:
            row = error_record(error, where)
            if first:
                self.first_record = row
            elif error is not self.first:
                self.late_errors.append(row)
        except BaseException as recording_error:
            self.error_recording_incomplete = True
            try:
                row = {"where": where, "type": type(error).__name__,
                       "message": "exception rendering/storage failed",
                       "recording_error_type": type(recording_error).__name__}
                if first:
                    self.first_record = row
                else:
                    self.late_errors.append(row)
            except BaseException:
                pass

    def check(self):
        if time.monotonic() > self.started + FINAL_SECONDS:
            raise TimeoutError("evidence finalization deadline")

    def path(self, name):
        if (not isinstance(name, str) or not name or "\\" in name or
                name.startswith("/") or any(x in ("", ".", "..") for x in name.split("/"))):
            raise ValueError("bounded relative evidence path")
        value = self.root.joinpath(*name.split("/"))
        value.parent.mkdir(parents=True, exist_ok=True)
        return value

    def reserve(self, count, single_limit=MAX_SINGLE_FILE_BYTES):
        self.check()
        if type(count) is not int or not 0 <= count <= single_limit:
            raise ValueError("single evidence write cap")
        if self.write_reserved + count > MAX_ARTIFACT_BYTES:
            raise ValueError("aggregate evidence write cap")
        self.write_reserved += count

    def _close(self, fd, label, primary):
        closed = False
        try:
            os.close(fd)
            closed = True
        except BaseException as error:
            self.record_error(error, label)
            if primary is None:
                primary = error, error.__traceback__
        try:
            self.cleanup.append({"where": label, "close_confirmed": closed})
        except BaseException as error:
            self.cleanup_recording_incomplete = True
            self.record_error(error, label + ":record")
            if primary is None:
                primary = error, error.__traceback__
        return primary, closed

    def _write_fd(self, fd, data, attempt):
        offset = 0
        while offset < len(data):
            self.check()
            count = os.write(fd, data[offset:])
            if type(count) is not int or not 0 < count <= len(data) - offset:
                raise OSError("zero or invalid os.write progress")
            offset += count
            attempt["written_prefix_bytes"] = offset
            self.write_completed += count
        os.fsync(fd)
        attempt["fsync_confirmed"] = True

    def write_bytes(self, name, data):
        if type(data) is not bytes:
            raise TypeError("bytes evidence required")
        if name in self.files or len(self.files) >= MAX_FILES:
            raise ValueError("create-only file inventory")
        self.reserve(len(data))
        path = self.path(name)
        row = {"name": name, **pin(data), "complete": False}
        self.files[name] = row
        attempt = {"name": name, "operation": "create", "written_prefix_bytes": 0,
                   "fsync_confirmed": False, "close_confirmed": False}
        self.attempts.append(attempt)
        fd, primary = None, None
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            self._write_fd(fd, data, attempt)
            row["metadata_decimal"] = metadata(os.fstat(fd))
        except BaseException as error:
            self.record_error(error, "write:" + name)
            primary = (error, error.__traceback__)
        finally:
            if fd is not None:
                primary, closed = self._close(fd, "close-write:" + name, primary)
                attempt["close_confirmed"] = closed
        if primary is not None:
            error, tb = primary
            raise error.with_traceback(tb)
        row["complete"] = True
        return dict(row)

    def write_json(self, name, value):
        return self.write_bytes(name, canonical(value))

    def read_bytes(self, name):
        row = self.files[name]
        if not row["complete"]:
            raise ValueError("cannot consume incomplete evidence")
        path = self.path(name)
        fd, primary, result = None, None, None
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_size != row["bytes"]:
                raise ValueError("saved file size or type changed")
            if self.read_bytes_count() + before.st_size > MAX_READ_BYTES:
                raise ValueError("saved evidence read budget")
            chunks = []
            remaining = before.st_size
            while remaining:
                self.check()
                block = os.read(fd, min(65536, remaining))
                if not block:
                    raise EOFError("saved evidence incomplete")
                self.read_completed += len(block)
                remaining -= len(block)
                chunks.append(block)
            result = b"".join(chunks)
            after = os.fstat(fd)
            if metadata(before) != metadata(after) or pin(result) != {
                    "bytes": row["bytes"], "sha256": row["sha256"]}:
                raise ValueError("saved evidence identity changed")
        except BaseException as error:
            self.record_error(error, "read:" + name)
            primary = (error, error.__traceback__)
        finally:
            if fd is not None:
                primary, _ = self._close(fd, "close-read:" + name, primary)
        if primary is not None:
            error, tb = primary
            raise error.with_traceback(tb)
        return result

    def read_bytes_count(self):
        return self.read_completed

    def read_json(self, name):
        return json.loads(self.read_bytes(name))

    def trace(self, value):
        data = canonical({"sequence": self.trace_sequence, **value})
        if self.trace_bytes + len(data) > TRACE_LIMIT:
            raise ValueError("root trace limit")
        self.reserve(len(data))
        path = self.path("ROOT_AUDIT.jsonl")
        flags = os.O_WRONLY | os.O_NOFOLLOW
        flags |= os.O_APPEND if self.trace_created else os.O_CREAT | os.O_EXCL
        self.files.setdefault("ROOT_AUDIT.jsonl", {
            "name": "ROOT_AUDIT.jsonl", "bytes": 0,
            "sha256": self.trace_hash.hexdigest(), "complete": False})
        self.files["ROOT_AUDIT.jsonl"]["complete"] = False
        fd, primary = None, None
        attempt = {"name": "ROOT_AUDIT.jsonl", "operation": "append",
                   "sequence": self.trace_sequence, "written_prefix_bytes": 0,
                   "fsync_confirmed": False}
        self.attempts.append(attempt)
        try:
            fd = os.open(path, flags, 0o600)
            self.trace_created = True
            self._write_fd(fd, data, attempt)
            self.trace_hash.update(data)
            self.trace_bytes += len(data)
            self.trace_sequence += 1
            self.files["ROOT_AUDIT.jsonl"] = {
                "name": "ROOT_AUDIT.jsonl", "bytes": self.trace_bytes,
                "sha256": self.trace_hash.hexdigest(), "complete": True,
                "metadata_decimal": metadata(os.fstat(fd))}
        except BaseException as error:
            self.record_error(error, "trace")
            primary = (error, error.__traceback__)
            if "ROOT_AUDIT.jsonl" in self.files:
                self.files["ROOT_AUDIT.jsonl"]["complete"] = False
        finally:
            if fd is not None:
                primary, _ = self._close(fd, "close-trace", primary)
        if primary is not None:
            if "ROOT_AUDIT.jsonl" in self.files:
                self.files["ROOT_AUDIT.jsonl"]["complete"] = False
            error, tb = primary
            raise error.with_traceback(tb)

    def snapshot(self):
        return {"files": [dict(self.files[k]) for k in sorted(self.files)],
                "attempts": list(self.attempts), "cleanup": list(self.cleanup),
                "write_reserved_bytes": self.write_reserved,
                "write_completed_bytes": self.write_completed,
                "read_bytes": self.read_completed, "root_trace_records": self.trace_sequence,
                "first_error": self.first_record, "late_errors": list(self.late_errors),
                "error_recording_incomplete": self.error_recording_incomplete,
                "cleanup_recording_incomplete": self.cleanup_recording_incomplete}
