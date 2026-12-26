"""Bounded typed originals for the new fixed conditional-route qualification."""
from collections import Counter
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import re
import time
from checked_io import write_bytes
from n4_fraction import encode as qencode, decode as qdecode
from outer_support import record

def encode(value, depth=0):
    if depth > 32:
        raise ValueError("Bounded typed-record nesting")
    if value is None or type(value) in (bool, str):
        return value
    if type(value) is int:
        if abs(value).bit_length() > 4096:
            raise ValueError("Integer record bit bound")
        return value
    if type(value) is Q:
        return {"q": qencode(value)}
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("Finite metadata F64")
        return {"f64": value.hex()}
    if type(value) is tuple:
        return {"tuple": [encode(x, depth+1) for x in value]}
    if type(value) is list:
        return {"list": [encode(x, depth+1) for x in value]}
    if type(value) is dict and all(type(k) is str for k in value):
        return {"dict": [[k, encode(value[k], depth+1)] for k in sorted(value)]}
    raise TypeError("Only complete declared scalar-container records")

def decode(value, depth=0):
    if depth > 32:
        raise ValueError("Bounded typed-record nesting")
    if value is None or type(value) in (bool, str, int):
        return value
    if type(value) is not dict or len(value) != 1:
        raise ValueError("Typed record tag")
    tag, data = next(iter(value.items()))
    if tag == "q":
        return qdecode(data)
    if tag == "f64":
        result = float.fromhex(data)
        if not math.isfinite(result) or result.hex() != data:
            raise ValueError("Canonical F64 record")
        return result
    if tag in ("tuple", "list"):
        if type(data) is not list:
            raise ValueError("Container payload")
        items = [decode(x, depth+1) for x in data]
        return tuple(items) if tag == "tuple" else items
    if tag == "dict":
        if type(data) is not list:
            raise ValueError("Dictionary payload")
        pairs = [(p[0], decode(p[1], depth+1)) for p in data
                 if type(p) is list and len(p) == 2 and type(p[0]) is str]
        if len(pairs) != len(data) or [k for k,v in pairs] != sorted({k for k,v in pairs}):
            raise ValueError("Complete unique sorted dictionary keys")
        return dict(pairs)
    raise ValueError("Unknown typed record")

class Store:
    def __init__(self, root, deadline):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        self.deadline = deadline
        self.attempted = self.completed = self.completed_bytes = 0
        self.labels = Counter()
        self.files = {}
        self.pending = None
        self.closed = False

    def gate(self):
        if self.closed:
            raise RuntimeError("Closed record store")
        if time.monotonic() >= self.deadline:
            raise TimeoutError("Conditional-route cooperative deadline")

    def retain(self, label, value):
        self.attempted += 1
        self.gate()
        if type(label) is not str or re.fullmatch("[A-Z_]{1,64}", label) is None:
            raise ValueError("Declared record label")
        if self.attempted > 128:
            raise ValueError("Fixed128 attempted-record cap")
        envelope = {"schema": "conditional-route.typed-original.v1", "ordinal": self.attempted,
                    "label": label, "value": encode(value)}
        raw = (json.dumps(envelope, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        name = "%04d_%s.json" % (self.attempted, label)
        expected = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.pending = {"path": name, "label": label, "expected": expected}
        if len(raw) > 262144 or self.completed_bytes + len(raw) > (4 << 20):
            raise ValueError("Fixed per-record or aggregate retained-byte cap")
        write_bytes(self.root/name, raw)
        if record(self.root/name) != expected:
            raise OSError("Actual retained original differs")
        self.files[name] = expected
        self.completed += 1
        self.completed_bytes += len(raw)
        self.labels[label] += 1
        self.pending = None
        return name

    def readback(self):
        self.gate()
        if self.pending is not None or self.attempted != self.completed:
            raise ValueError("Only complete returned records can pass readback")
        actual = {p.name for p in self.root.iterdir()}
        if actual != set(self.files):
            raise ValueError("Complete original record membership")
        rows = []
        for ordinal, name in enumerate(sorted(self.files), 1):
            self.gate()
            path = self.root/name
            if record(path) != self.files[name]:
                raise OSError("Original record bytes changed")
            raw = path.read_bytes()
            value = json.loads(raw)
            restored = decode(value["value"])
            if (value.get("schema") != "conditional-route.typed-original.v1"
                    or value.get("ordinal") != ordinal
                    or encode(restored) != value["value"]):
                raise ValueError("Complete canonical typed original readback")
            rows.append({"path": name, **self.files[name], "label": value["label"],
                         "decoded_without_selector_replay": True})
        return {"records": rows, "count": len(rows),
                "complete_typed_readback": True, "model_or_selector_replay": False}

    def status(self):
        pending = None if self.pending is None else dict(self.pending)
        if pending is not None:
            try:
                path = self.root/pending["path"]
                pending["actual_written_file"] = record(path) if path.exists() else None
            except BaseException as error:
                pending["actual_file_read_error"] = type(error).__name__ + ":" + str(error)
        return {"attempted": self.attempted, "completed": self.completed,
                "completed_bytes": self.completed_bytes, "labels": dict(self.labels),
                "files": dict(self.files), "pending": pending, "closed": self.closed}

    def close(self):
        self.closed = True
        if self.pending is not None:
            raise OSError("An incomplete original record remains; prefix preserved")
