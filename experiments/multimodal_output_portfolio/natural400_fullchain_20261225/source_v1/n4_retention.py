"""Create-only returned-object retention; failures never become successful rows."""
from dataclasses import fields, is_dataclass
import hashlib
import io
import json
import math
import os
import struct
from pathlib import Path
import time
from types import ModuleType
from n4_return_pack import MAX_RECORDS, PackWriter, admit_name, compact, content_key
import numpy as np

def write_complete(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise OSError("Non-progressing write")
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError("Returned bytes failed readback")

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")

class Store:
    def __init__(self, root, *, seconds=90.0, raw_cap=256 << 20):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        self.deadline = time.monotonic() + seconds
        self.cap = raw_cap
        self.bytes = 0
        self.sequence = 0
        self.capture_sequence = 0
        self.records = {}
        self.last_return_sha256 = None

    def gate(self):
        if time.monotonic() >= self.deadline or self.bytes >= self.cap:
            raise RuntimeError("Cooperative boundary reached before next operation")

    def event(self, tag, data):
        self.sequence += 1
        raw = encoded({"sequence": self.sequence, "tag": tag, "data": data})
        write_complete(self.root / "events" / f"{self.sequence:07d}.json", raw)
        self.bytes += len(raw)

    def capture(self, name, value, *, completed_call=None):
        admit_name(name)
        wall, cpu = time.monotonic(), time.process_time()
        self.capture_sequence += 1
        directory = self.root / name
        directory.mkdir(parents=True, exist_ok=False)
        intent = compact({"capture_sequence": self.capture_sequence, "name": name,
                          "computation_returned": completed_call})
        intent_error = None
        try:
            write_complete(directory / "RETURNED.json", intent)
        except BaseException as error:
            # Still attempt the completed value; an intent-write error is fatal later.
            intent_error = error
        finally:
            if (directory / "RETURNED.json").is_file():
                self.bytes += (directory / "RETURNED.json").stat().st_size
        writer = PackWriter(directory / "PAYLOAD.pack")
        pending, seen, nodes = {}, {}, []
        array_count = 0
        array_keys = set()
        reused = 0

        def intern(kind, raw):
            nonlocal reused
            key = content_key(kind, raw)
            prior = pending.get(key, self.records.get(key))
            if prior is not None:
                if prior != len(raw):
                    raise OSError("Content identity has inconsistent length")
                reused += 1
            else:
                if len(self.records) + len(pending) >= 2000000:
                    raise ValueError("Total content-index bound exceeded")
                writer.append(kind, raw)
                pending[key] = len(raw)
            return key

        def walk(x, depth=0):
            nonlocal array_count
            if depth > 256:
                raise ValueError("Typed graph recursion bound")
            if x is None or type(x) in (str, bool, int):
                return x
            if type(x) is bytes:
                return {"python_bytes": intern("bytes", x), "length": len(x)}
            if type(x) is float:
                return {"python_float_hex": x.hex(), "ieee754_le_hex": struct.pack("<d", x).hex()}
            if isinstance(x, ModuleType):
                filename = getattr(x, "__file__", None)
                return {"module": x.__name__, "source_file": filename,
                        "sha256": None if filename is None else hashlib.sha256(Path(filename).read_bytes()).hexdigest()}
            if isinstance(x, np.generic):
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
                    stream = io.BytesIO()
                    np.save(stream, x, allow_pickle=False)
                    raw = stream.getvalue()
                    key = intern("npy", raw)
                    array_count += 1
                    array_keys.add(key)
                    row = {"kind": "array", "content": key, "bytes": len(raw),
                           "dtype": x.dtype.str, "shape": list(x.shape)}
                elif type(x) is dict:
                    row = {"kind": "dict", "items": [[walk(k, depth + 1), walk(v, depth + 1)] for k, v in x.items()]}
                elif type(x) in (tuple, list):
                    row = {"kind": type(x).__name__, "items": [walk(v, depth + 1) for v in x]}
                else:
                    values = {f.name: getattr(x, f.name) for f in fields(x)} if is_dataclass(x) else vars(x)
                    row = {"kind": "class", "class": type(x).__module__ + "." + type(x).__qualname__,
                           "fields": [[k, walk(v, depth + 1)] for k, v in values.items()]}
                nodes[token] = intern("node", compact(row))
                return {"object_ref": token}
            raise TypeError("Unsupported returned value type: " + str(type(x)))

        failure = None
        try:
            root = walk(value)
            graph = intern("graph", compact({"root": root, "nodes": nodes}))
        except BaseException as error:
            failure = error
        try:
            pack = writer.finish()
        except BaseException as error:
            if failure is None:
                failure = error
        finally:
            self.bytes += writer.written
        if failure is not None:
            raise failure
        if intent_error is not None:
            raise intent_error
        record = {"schema": "hepta.natural400.return.v1", "name": name,
                  "capture_sequence": self.capture_sequence, "graph": graph,
                  "returned_intent_sha256": hashlib.sha256(intent).hexdigest(),
                  "pack": {"path": "PAYLOAD.pack", **pack},
                  "new_content_records": len(pending), "reused_content_records": reused,
                  "array_objects": array_count, "unique_array_contents": len(array_keys),
                  "previous_return_sha256": self.last_return_sha256,
                  "capture_before_manifest_wall_seconds": time.monotonic() - wall,
                  "capture_before_manifest_process_cpu_seconds": time.process_time() - cpu}
        raw = compact(record)
        write_complete(directory / "RETURN.json", raw)
        self.bytes += len(raw)
        self.records.update(pending)
        self.last_return_sha256 = hashlib.sha256(raw).hexdigest()
        self.event("return_retained", {"name": name, "arrays": array_count,
                                      "total_retained_bytes": self.bytes})
        if self.bytes > self.cap:
            self.event("cap_crossed_after_retention", {"name": name, "cap": self.cap})
            raise RuntimeError("Completed return retained; next computation prohibited")
