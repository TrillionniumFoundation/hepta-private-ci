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

    def gate(self):
        if time.monotonic() >= self.deadline or self.bytes >= self.cap:
            raise RuntimeError("Cooperative boundary reached before next operation")

    def event(self, tag, data):
        self.sequence += 1
        raw = encoded({"sequence": self.sequence, "tag": tag, "data": data})
        write_complete(self.root / "events" / f"{self.sequence:07d}.json", raw)
        self.bytes += len(raw)

    def capture(self, name, value):
        directory = self.root / name
        directory.mkdir(parents=True, exist_ok=False)
        seen, arrays = {}, []
        def walk(x):
            if x is None or type(x) in (str, bool, int):
                return x
            if type(x) is float:
                return {"python_float_hex": x.hex(), "ieee754_le_hex": struct.pack("<d", x).hex()}
            if isinstance(x, ModuleType):
                filename = getattr(x, "__file__", None)
                return {"module": x.__name__, "source_file": filename,
                        "sha256": None if filename is None else hashlib.sha256(Path(filename).read_bytes()).hexdigest()}
            if isinstance(x, np.generic):
                return {"numpy_scalar_dtype": x.dtype.str, "raw_hex": x.tobytes().hex()}
            if isinstance(x, (np.ndarray, dict, tuple, list)) or is_dataclass(x) or hasattr(x, "__dict__"):
                key = id(x)
                if key in seen:
                    return {"object_ref": seen[key]}
                token = len(seen)
                seen[key] = token
                if type(x) is np.ndarray:
                    if x.dtype.hasobject:
                        raise TypeError("Object array cannot be retained")
                    stream = io.BytesIO()
                    np.save(stream, x, allow_pickle=False)
                    raw = stream.getvalue()
                    digest = hashlib.sha256(raw).hexdigest()
                    filename = "arrays/" + digest + ".npy"
                    destination = self.root / filename
                    if destination.exists():
                        if destination.read_bytes() != raw:
                            raise OSError("Content-addressed return bytes differ")
                    else:
                        write_complete(destination, raw)
                        self.bytes += len(raw)
                    row = {"path": filename, "bytes": len(raw),
                           "sha256": hashlib.sha256(raw).hexdigest(),
                           "dtype": x.dtype.str, "shape": list(x.shape), "object_id": token}
                    arrays.append(row)
                    return row
                if type(x) is dict:
                    return {"object_id": token, "dict_items": [[walk(k), walk(v)] for k, v in x.items()]}
                if type(x) in (tuple, list):
                    return {"object_id": token, type(x).__name__: [walk(v) for v in x]}
                values = {f.name: getattr(x, f.name) for f in fields(x)} if is_dataclass(x) else vars(x)
                return {"object_id": token, "class": type(x).__module__ + "." + type(x).__qualname__,
                        "fields": [[k, walk(v)] for k, v in values.items()]}
            raise TypeError("Unsupported returned value type: " + str(type(x)))
        structure = walk(value)
        raw = encoded({"schema": "hepta.full-graph.return.v1", "value": structure,
                       "arrays": arrays})
        write_complete(directory / "RETURN.json", raw)
        self.bytes += len(raw)
        # Return persistence precedes any cap decision. No next call occurs over cap.
        self.event("return_retained", {"name": name, "arrays": len(arrays),
                                      "total_retained_bytes": self.bytes})
        if self.bytes > self.cap:
            self.event("cap_crossed_after_retention", {"name": name, "cap": self.cap})
            raise RuntimeError("Completed return retained; next computation prohibited")
