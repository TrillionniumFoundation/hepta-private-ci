"""Independent per-case original returns; never uses the writer under test.

Every completed value is serialized and appended before inspection. Only the
case close fsyncs both files and reads their complete bytes back. The caller
must close successfully before accepting that case. No external action may
inherit this pure-fixture buffering contract.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import time
import traceback
import numpy as np

CAP = 32 << 20
META_CAP = 1 << 20
BYTE_FILE = "BYTES.raw"
RETURN_FILE = "RETURNS.jsonl"


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def error_value(error):
    return None if error is None else {"type": type(error).__name__, "message": str(error)}


class Originals:
    """A two-file append channel, isolated from all injected writer failures."""
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        self.sequence = 0
        self.records = []
        self.blobs = {}
        self.positions = {BYTE_FILE: 0, RETURN_FILE: 0}
        self.hashes = {name: hashlib.sha256() for name in self.positions}
        self.fds = {}
        self.timing = {}
        self.error = None
        self.errors = []
        self.pending = None
        self.close_attempted = False
        self.acknowledged_complete = False
        self.actual_files = []
        try:
            for name in self.positions:
                self.fds[name] = os.open(self.root / name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except BaseException:
            for fd in self.fds.values():
                os.close(fd)
            raise

    @property
    def bytes(self):
        return sum(self.positions.values())

    def _observe(self, label, function, *args):
        row = self.timing.setdefault(label, {"attempted": 0, "returned": 0,
            "failed": 0, "wall_seconds": 0.0, "cpu_seconds": 0.0})
        row["attempted"] += 1
        wall, cpu = time.monotonic(), time.process_time()
        try:
            value = function(*args)
            row["returned"] += 1
            return value
        except BaseException:
            row["failed"] += 1
            raise
        finally:
            row["wall_seconds"] += time.monotonic() - wall
            row["cpu_seconds"] += time.process_time() - cpu

    def _fail(self, stage, error):
        if self.error is None:
            self.error = error
        self.errors.append({"stage": stage, **error_value(error)})

    def _append(self, name, raw):
        if self.error is not None or self.close_attempted:
            raise RuntimeError("Independent original channel is failed or closed")
        if type(raw) is not bytes or self.bytes + len(raw) > CAP:
            raise RuntimeError("Independent evidence byte bound")
        start = self.positions[name]
        view = memoryview(raw)
        try:
            while view:
                count = self._observe("append_" + name, os.write, self.fds[name], view)
                if type(count) is not int or not 0 < count <= len(view):
                    raise OSError("Non-progressing independent evidence write")
                self.hashes[name].update(view[:count])
                self.positions[name] += count
                view = view[count:]
        except BaseException as error:
            self._fail("append_" + name, error)
            raise
        return {"name": name, "offset": start, "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest()}

    def blob(self, raw):
        if type(raw) is not bytes:
            raise TypeError("Immutable literal evidence")
        digest = hashlib.sha256(raw).hexdigest()
        if digest not in self.blobs:
            self.blobs[digest] = self._append(BYTE_FILE, raw)
        elif self.blobs[digest]["bytes"] != len(raw):
            raise OSError("Literal content identity differs")
        return dict(self.blobs[digest])

    def plain(self, value, depth=0):
        if depth > 256:
            raise ValueError("Literal evidence depth")
        if value is None or type(value) in (bool, int, str):
            return value
        if type(value) is float:
            return {"float_hex": value.hex(), "F64_le": struct.pack("<d", value).hex()}
        if type(value) is bytes:
            return {"original_bytes": self.blob(value)}
        if type(value) is np.ndarray:
            return {"dtype": value.dtype.str, "shape": list(value.shape),
                    "original": self.blob(value.tobytes(order="C"))}
        if isinstance(value, Path):
            return {"original_path": str(value)}
        if type(value) in (tuple, list):
            return {"kind": type(value).__name__,
                    "items": [self.plain(x, depth + 1) for x in value]}
        if type(value) is dict:
            return {"kind": "dict", "items": [[self.plain(k, depth + 1),
                    self.plain(v, depth + 1)] for k, v in value.items()]}
        raise TypeError("Unsupported literal evidence type: " + str(type(value)))

    def save(self, label, value):
        # No deadline check before preserving a completed return.
        self.sequence += 1
        self.pending = {"sequence": self.sequence, "label": label}
        try:
            raw = self._observe("metadata_JSON_encode", encode,
                {"sequence": self.sequence, "label": label, "value": self.plain(value)})
            if len(raw) > META_CAP:
                raise RuntimeError("Literal metadata bound")
            item = self._append(RETURN_FILE, raw)
            self.records.append({**self.pending, **item})
            self.pending = None
        except BaseException as error:
            self._fail("save_return", error)
            raise

    def observe(self, label, function, *args, **kwargs):
        value = error = None
        try:
            value = function(*args, **kwargs)
        except BaseException as caught:
            error = caught
        self.save(label, {"returned": error is None, "value": value,
            "error": None if error is None else {"type": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exception(error)}})
        return value, error

    def _read(self, name):
        path = self.root / name
        with path.open("rb") as handle:
            before = os.fstat(handle.fileno())
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_size > CAP):
                raise ValueError("Bounded single-link independent evidence")
            raw = handle.read(CAP + 1)
            after = os.fstat(handle.fileno())
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if identity(before) != identity(after) or len(raw) != before.st_size:
            raise OSError("Independent original changed during readback")
        self.actual_files.append({"name": name, "bytes": len(raw),
                                  "sha256": hashlib.sha256(raw).hexdigest()})
        if len(raw) != self.positions[name] or hashlib.sha256(raw).digest() != self.hashes[name].digest():
            raise OSError("Complete independent original readback differs")
        items = list(self.blobs.values()) if name == BYTE_FILE else self.records
        cursor = 0
        for item in items:
            part = raw[cursor:cursor + item["bytes"]]
            if (item["offset"] != cursor or len(part) != item["bytes"]
                or hashlib.sha256(part).hexdigest() != item["sha256"]):
                raise OSError("Independent original index differs")
            cursor += item["bytes"]
        if cursor != len(raw):
            raise OSError("Independent original has an incomplete tail")

    def close(self):
        if self.close_attempted:
            raise RuntimeError("Independent originals close is one-shot")
        self.close_attempted = True
        for name, fd in self.fds.items():
            try:
                self._observe("fsync_" + name, os.fsync, fd)
            except BaseException as error:
                self._fail("fsync_" + name, error)
            finally:
                try:
                    self._observe("close_" + name, os.close, fd)
                except BaseException as error:
                    self._fail("close_" + name, error)
        for name in self.positions:
            try:
                self._observe("complete_readback_" + name, self._read, name)
            except BaseException as error:
                self._fail("readback_" + name, error)
        directory = None
        try:
            directory = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
            self._observe("directory_fsync", os.fsync, directory)
        except BaseException as error:
            self._fail("directory_fsync", error)
        finally:
            if directory is not None:
                try:
                    os.close(directory)
                except BaseException as error:
                    self._fail("directory_close", error)
        if self.error is not None:
            raise self.error
        self.acknowledged_complete = True

    def summary(self):
        return {"schema": "hepta.independent-case-originals.v2",
            "files": list(self.actual_files), "sequence": self.sequence,
            "records": list(self.records), "blobs": list(self.blobs.values()),
            "bytes": self.bytes, "pending_return": self.pending,
            "recorded_returns": len(self.records),
            "durably_retained_returns": len(self.records) if self.acknowledged_complete else 0,
            "acknowledged_complete": self.acknowledged_complete,
            "close_attempted": self.close_attempted, "errors": list(self.errors),
            "timing": self.timing,
            "timing_scope": "Independent channel only. JSON encode excludes plain traversal; append, fsync, close and readback are measured separately. No unmeasured wall residual is attributed.",
            "not_the_tested_writer_ACK": True}
