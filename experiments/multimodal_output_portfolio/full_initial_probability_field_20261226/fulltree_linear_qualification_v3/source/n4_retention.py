"""Aggregate append retention: complete original words before caller assertions."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import hashlib
import io
import os
from pathlib import Path
import struct
import time
from types import ModuleType
import numpy as np
import n4_fraction
from n4_return_pack import (
    CAPTURE, EVENT, FILE, MAX_CAPTURES, MAX_RECORDS, MAX_TOTAL_RECORDS,
    FrameLog, admit_name, compact, content_key)

TAIL_EVENT_RESERVE = 1 << 20


def write_complete(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    failure = None
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if type(n) is not int or not 0 < n <= len(view):
                raise OSError("Non-progressing or invalid metadata write")
            view = view[n:]
        os.fsync(fd)
    except BaseException as error:
        failure = error
    finally:
        try: os.close(fd)
        except BaseException as error:
            if failure is None: failure = error
    if failure is not None:
        raise failure
    if path.read_bytes() != raw:
        raise OSError("Metadata bytes failed readback")


def encoded(value):
    return compact(value)


class Store:
    def __init__(self, root, *, seconds=90.0, raw_cap=256 << 20):
        if type(raw_cap) is not int or not 1 <= raw_cap <= 3 << 30:
            raise ValueError("Declared raw cap must be between one byte and 3 GiB")
        if type(seconds) not in (int, float) or not 0 < seconds <= 3600:
            raise ValueError("Positive bounded cooperative seconds required")
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        self.deadline = time.monotonic() + seconds
        self.cap = raw_cap
        self.sequence = self.capture_sequence = self.captures_retained = 0
        self.records = {}
        self.array_cache = {}
        self.storage_timing = {}
        self.names = set()
        self.last_return_sha256 = None
        self.failed = False
        self.failure_retention_errors = []
        self.writer = FrameLog(self.root / FILE)
        self.bytes = self.writer.written
        self.tail_event_bytes = 0

    def _measure(self, label, function, *args):
        row = self.storage_timing.setdefault(label, {"attempted": 0, "returned": 0,
            "failed": 0, "wall_seconds": 0.0, "cpu_seconds": 0.0})
        row["attempted"] += 1
        wall, cpu = time.monotonic(), time.process_time()
        try:
            value = function(*args)
        except BaseException:
            row["failed"] += 1
            raise
        else:
            row["returned"] += 1
            return value
        finally:
            row["wall_seconds"] += time.monotonic() - wall
            row["cpu_seconds"] += time.process_time() - cpu

    def timing_report(self):
        return {"schema": "hepta.natural400.storage-timing.v3",
            "capture_sequence": self.capture_sequence,
            "captures_retained": self.captures_retained,
            "array_cache_entries": len(self.array_cache),
            "physical_bytes_observed": self.bytes,
            "store_failed": self.failed, "writer_poisoned": self.writer.poisoned,
            "writer_closed": self.writer.closed,
            "array_operations": {k: dict(v) for k, v in self.storage_timing.items()},
            "frame_operations": {k: dict(v) for k, v in self.writer.timing.items()},
            "frame_fsync_attempted": self.writer.sync_attempts,
            "frame_fsync_returned": self.writer.sync_returned,
            "frames_acknowledged": self.writer.frames_acknowledged,
            "measurement_scope": "Timers are observed elapsed/CPU, not an explanation of scheduler or device waits.",
            "timing_layers_overlap": "Array/write timings are included in capture precommit; do not add nested layers."}

    def _refresh(self):
        self.bytes = max(self.writer.written, (self.root / FILE).stat().st_size)

    def gate(self):
        if (self.failed or self.writer.poisoned or self.writer.closed
                or time.monotonic() >= self.deadline or self.bytes >= self.cap):
            raise RuntimeError("Cooperative or failed-storage boundary before next operation")

    def _failure(self, stage, name, completed_call, error):
        self.failed = True
        try: self._refresh()
        except BaseException as secondary:
            self.failure_retention_errors.append({"stage": "size", "error": repr(secondary)})
        row = {"schema": "hepta.natural400.aggregate-storage-failure.v2",
               "stage": stage, "name": name, "capture_sequence": self.capture_sequence,
               "computation_returned": completed_call,
               "capture_retained_acknowledged": self.captures_retained,
               "error": {"type": type(error).__name__, "message": str(error)},
               "frame_poisoned": self.writer.poisoned, "physical_bytes_observed": self.bytes,
               "last_return_sha256": self.last_return_sha256,
               "frame_fsync_attempted": self.writer.sync_attempts,
               "frame_fsync_returned": self.writer.sync_returned,
               "acknowledged_frames": self.writer.frames_acknowledged}
        try:
            path = self.root / "STORAGE_FAILURE.json"
            if not path.exists():
                write_complete(path, compact(row))
        except BaseException as secondary:
            self.failure_retention_errors.append({"stage": "failure_marker", "error": repr(secondary)})

    def event(self, tag, data):
        if type(tag) is not str or not tag or len(tag) > 256:
            raise ValueError("Bounded event tag required")
        self.sequence += 1
        begin = {"event_sequence": self.sequence, "tag": tag, "data": data}
        estimate = len(compact(begin)) + 4096
        if self.bytes >= self.cap and self.tail_event_bytes + estimate > TAIL_EVENT_RESERVE:
            raise RuntimeError("Post-cap event reserve exhausted")
        before = self.writer.written
        try:
            self.writer.begin(EVENT, begin)
            self.writer.finish({"schema": "hepta.natural400.event-commit.v2",
                                "status": "complete", "event_sequence": self.sequence})
        except BaseException as error:
            self._failure("event", tag, None, error)
            raise
        finally:
            self._refresh()
        if self.bytes > self.cap:
            self.tail_event_bytes += self.bytes - max(before, self.cap)
            if before < self.cap:
                self.failed = True
                raise RuntimeError("Event retained but raw cap crossed before the next operation")

    def capture(self, name, value, *, completed_call=None):
        admit_name(name)
        if self.failed or name in self.names or self.capture_sequence >= MAX_CAPTURES:
            raise RuntimeError("Failed store, duplicate name or capture-count bound")
        wall, cpu = time.monotonic(), time.process_time()
        self.capture_sequence += 1
        self.names.add(name)
        begin = {"capture_sequence": self.capture_sequence, "name": name,
                 "computation_returned": completed_call,
                 "role": "actual_capture_begin_not_a_success_ack"}
        pending, seen, nodes = {}, {}, []
        pending_arrays = {}
        array_count = reused = 0
        array_keys = set()

        def intern(kind, raw):
            nonlocal reused
            key = content_key(kind, raw)
            prior = pending.get(key, self.records.get(key))
            if prior is not None:
                if prior != len(raw):
                    raise OSError("Content identity has inconsistent length")
                reused += 1
            else:
                if len(self.records) + len(pending) >= MAX_TOTAL_RECORDS:
                    raise ValueError("Total content-index bound exceeded")
                self.writer.append(kind, raw)
                pending[key] = len(raw)
            return key

        def array_content(x):
            nonlocal reused
            # Only exact unstructured metadata-free C-order F64 words use this
            # cache. No object id, writeable flag, or claimed owner seal is trusted.
            eligible = (x.dtype == np.dtype("<f8") and x.dtype.metadata is None
                        and x.dtype.fields is None and x.flags.c_contiguous)
            if eligible:
                def read_words():
                    raw_words = x.tobytes(order="C")
                    return raw_words, hashlib.sha256(raw_words).hexdigest()
                raw_words, word_sha = self._measure("fresh_F64_words_and_hash", read_words)
                word_key = (x.dtype.str, tuple(x.shape), word_sha)
                prior = pending_arrays.get(word_key, self.array_cache.get(word_key))
                if prior is not None:
                    key, length = prior
                    if pending.get(key, self.records.get(key)) != length:
                        raise OSError("Array cache must reference committed or current-frame content")
                    reused += 1
                    row = self.storage_timing.setdefault("npy_cache_hit", {"attempted": 0,
                        "returned": 0, "failed": 0, "wall_seconds": 0.0, "cpu_seconds": 0.0})
                    row["attempted"] += 1; row["returned"] += 1
                    return key, length
                # Serialize the very words just hashed, rather than read the
                # mutable caller array a second time.
                saved = np.frombuffer(raw_words, dtype="<f8").reshape(x.shape)
            else:
                word_key, saved = None, x
            def serialize():
                stream = io.BytesIO()
                np.save(stream, saved, allow_pickle=False)
                return stream.getvalue()
            raw = self._measure("numpy_save", serialize)
            key = intern("npy", raw)
            if word_key is not None:
                pending_arrays[word_key] = (key, len(raw))
            return key, len(raw)

        def walk(x, depth=0):
            nonlocal array_count
            if depth > 256:
                raise ValueError("Typed graph recursion bound")
            if type(x) is Fraction:
                return n4_fraction.encode(x)
            if isinstance(x, Fraction):
                raise TypeError("Fraction subclasses cannot be retained")
            if x is None or type(x) in (str, bool, int):
                return x
            if type(x) is bytes:
                return {"python_bytes": intern("bytes", x), "length": len(x)}
            if type(x) is float:
                return {"python_float_hex": x.hex(),
                        "ieee754_le_hex": struct.pack("<d", x).hex()}
            if isinstance(x, ModuleType):
                filename = getattr(x, "__file__", None)
                return {"module": x.__name__, "source_file": filename,
                        "sha256": None if filename is None else
                        hashlib.sha256(Path(filename).read_bytes()).hexdigest()}
            if isinstance(x, np.generic):
                if x.dtype.hasobject or x.dtype.fields is not None:
                    raise TypeError("Object/structured NumPy scalar outside this profile")
                return {"numpy_scalar_dtype": x.dtype.str, "raw_hex": x.tobytes().hex()}
            if isinstance(x, (np.ndarray, dict, tuple, list)) or is_dataclass(x) or hasattr(x, "__dict__"):
                identity = id(x)
                if identity in seen:
                    return {"object_ref": seen[identity]}
                if len(nodes) >= MAX_RECORDS:
                    raise ValueError("Typed object graph bound exceeded")
                token = len(nodes)
                seen[identity] = token
                nodes.append(None)
                if type(x) is np.ndarray:
                    if x.dtype.hasobject:
                        raise TypeError("Object array cannot be retained")
                    key, raw_length = array_content(x)
                    array_count += 1
                    array_keys.add(key)
                    row = {"kind": "array", "content": key, "bytes": raw_length,
                           "dtype": x.dtype.str, "shape": list(x.shape)}
                elif type(x) is dict:
                    row = {"kind": "dict", "items": [[walk(k, depth + 1), walk(v, depth + 1)]
                                                    for k, v in x.items()]}
                elif type(x) in (tuple, list):
                    row = {"kind": type(x).__name__, "items": [walk(v, depth + 1) for v in x]}
                else:
                    values = ({field.name: getattr(x, field.name) for field in fields(x)}
                              if is_dataclass(x) else vars(x))
                    row = {"kind": "class",
                           "class": type(x).__module__ + "." + type(x).__qualname__,
                           "fields": [[k, walk(v, depth + 1)] for k, v in values.items()]}
                nodes[token] = intern("node", compact(row))
                return {"object_ref": token}
            raise TypeError("Unsupported returned value type: " + str(type(x)))

        try:
            self.writer.begin(CAPTURE, begin)
            root = walk(value)
            graph = intern("graph", compact({"root": root, "nodes": nodes}))
            manifest, receipt = self.writer.finish({
                "schema": "hepta.natural400.return.v2", "status": "complete",
                "name": name, "capture_sequence": self.capture_sequence, "graph": graph,
                "reused_content_records": reused, "array_objects": array_count,
                "unique_array_contents": len(array_keys),
                "previous_return_sha256": self.last_return_sha256,
                "capture_before_commit_wall_seconds": time.monotonic() - wall,
                "capture_before_commit_process_cpu_seconds": time.process_time() - cpu})
        except BaseException as error:
            # On logical failure retain already written content in a failed frame.
            # On I/O failure preserve the actual unfinished tail without appending.
            if self.writer.open_frame and not self.writer.poisoned:
                try:
                    self.writer.finish({"schema": "hepta.natural400.return.v2",
                        "status": "failed", "name": name, "capture_sequence": self.capture_sequence,
                        "previous_return_sha256": self.last_return_sha256,
                        "error": {"type": type(error).__name__, "message": str(error)},
                        "partial_nodes_seen": len(nodes), "array_objects_seen": array_count,
                        "partial_raw_contents": len(pending), "complete_graph_available": False})
                except BaseException as secondary:
                    self.failure_retention_errors.append({"stage": "failed_frame",
                                                         "error": repr(secondary)})
            self._failure("capture", name, completed_call, error)
            raise
        self.records.update(pending)
        self.array_cache.update(pending_arrays)
        self.last_return_sha256 = receipt["manifest_sha256"]
        self.captures_retained += 1
        self._refresh()
        # completed_call is already in this synchronized frame; no extra event.
        if self.bytes > self.cap:
            self.event("cap_crossed_after_retention", {"name": name, "cap": self.cap,
                "complete_return_retained": True, "capture_sequence": self.capture_sequence})
            self.failed = True
            raise RuntimeError("Completed return retained; next computation prohibited")

    def close(self):
        self.writer.close()
