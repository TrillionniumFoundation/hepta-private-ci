"""Typed original stages for the fixed shared-text pure qualification.

Rational/integer payloads use canonical hexadecimal, including the deliberately
oversized returned numerator. A paid return is written before the next
cooperative deadline check; OS write failures still remain failures.
"""
from collections import Counter
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import re
import time
from checked_io import write_bytes
from outer_support import record

RECORD_BITS = 131074
RECORD_COUNT = 160
ONE_RECORD_BYTES = 8 << 20
TOTAL_RECORD_BYTES = 32 << 20

def integer(value):
    if type(value) is not int or abs(value).bit_length() > RECORD_BITS:
        raise ValueError("Bounded exact record integer")
    return hex(value)

def restore_integer(word):
    if type(word) is not str or len(word) > (RECORD_BITS + 3)//4 + 4:
        raise ValueError("Bounded hexadecimal original")
    value = int(word, 16)
    if integer(value) != word:
        raise ValueError("Canonical exact original integer")
    return value

def encode(value, depth=0):
    if depth > 32: raise ValueError("Bounded typed-record nesting")
    if value is None or type(value) in (bool, str): return value
    if type(value) is int: return {"integer": integer(value)}
    if type(value) is Q:
        return {"rational": [integer(value.numerator), integer(value.denominator)]}
    if type(value) is float:
        if not math.isfinite(value): raise ValueError("Finite retained F64")
        return {"f64": value.hex()}
    if type(value) is tuple: return {"tuple": [encode(x, depth+1) for x in value]}
    if type(value) is list: return {"list": [encode(x, depth+1) for x in value]}
    if type(value) is dict and all(type(k) is str for k in value):
        return {"dict": [[k, encode(value[k], depth+1)] for k in sorted(value)]}
    raise TypeError("Complete declared scalar-container originals only")

def decode(value, depth=0):
    if depth > 32: raise ValueError("Bounded typed-record nesting")
    if value is None or type(value) in (bool, str): return value
    if type(value) is not dict or len(value) != 1: raise ValueError("Typed original tag")
    tag, data = next(iter(value.items()))
    if tag == "integer": return restore_integer(data)
    if tag == "rational":
        if type(data) is not list or len(data) != 2: raise ValueError("Complete rational original")
        numerator, denominator = map(restore_integer, data)
        if denominator <= 0: raise ValueError("Positive original denominator")
        result = Q(numerator, denominator)
        if [integer(result.numerator), integer(result.denominator)] != data:
            raise ValueError("Reduced original rational")
        return result
    if tag == "f64":
        result = float.fromhex(data)
        if not math.isfinite(result) or result.hex() != data: raise ValueError("Canonical F64 original")
        return result
    if tag in ("tuple", "list"):
        if type(data) is not list: raise ValueError("Complete container")
        result = [decode(x, depth+1) for x in data]
        return tuple(result) if tag == "tuple" else result
    if tag == "dict":
        if type(data) is not list: raise ValueError("Complete dictionary")
        pairs = [(p[0], decode(p[1], depth+1)) for p in data
                 if type(p) is list and len(p) == 2 and type(p[0]) is str]
        if len(pairs) != len(data) or [k for k,v in pairs] != sorted({k for k,v in pairs}):
            raise ValueError("Unique sorted original keys")
        return dict(pairs)
    raise ValueError("Unknown exact original tag")

class Store:
    def __init__(self, root, deadline):
        self.root = Path(root); self.root.mkdir(parents=True, exist_ok=False)
        self.deadline = deadline
        self.attempted = self.completed = self.completed_bytes = 0
        self.labels = Counter(); self.files = {}; self.pending = None; self.closed = False
    def gate(self):
        if self.closed: raise RuntimeError("Closed original store")
        if time.monotonic() >= self.deadline: raise TimeoutError("Shared-text cooperative deadline")
    def retain(self, label, value):
        self.attempted += 1
        if self.closed: raise RuntimeError("Closed original store")
        if type(label) is not str or re.fullmatch("[A-Z_]{1,64}", label) is None:
            raise ValueError("Fixed original event label")
        if self.attempted > RECORD_COUNT: raise ValueError("Fixed160 attempted-record cap")
        envelope = {"schema": "shared-text.typed-original.v1", "ordinal": self.attempted,
                    "label": label, "value": encode(value)}
        raw = (json.dumps(envelope, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        name = "%04d_%s.json" % (self.attempted, label)
        expected = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.pending = {"path": name, "label": label, "expected": expected}
        if len(raw) > ONE_RECORD_BYTES or self.completed_bytes + len(raw) > TOTAL_RECORD_BYTES:
            raise ValueError("Fixed complete per-record or aggregate byte cap")
        write_bytes(self.root/name, raw)
        if record(self.root/name) != expected: raise OSError("Complete retained original differs")
        self.files[name] = expected
        self.completed += 1; self.completed_bytes += len(raw); self.labels[label] += 1
        self.pending = None
        return name
    def readback(self):
        self.gate()
        if self.pending is not None or self.attempted != self.completed:
            raise ValueError("Incomplete original record")
        if {p.name for p in self.root.iterdir()} != set(self.files):
            raise ValueError("Exact original membership")
        rows = []
        for ordinal, name in enumerate(sorted(self.files), 1):
            self.gate(); path = self.root/name
            if record(path) != self.files[name]: raise OSError("Original bytes changed")
            value = json.loads(path.read_bytes()); restored = decode(value["value"])
            if (value.get("schema") != "shared-text.typed-original.v1"
                    or value.get("ordinal") != ordinal or encode(restored) != value["value"]):
                raise ValueError("Canonical complete original readback")
            rows.append({"path": name, **self.files[name], "label": value["label"],
                         "decoded_without_candidate_replay": True})
        return {"records": rows, "count": len(rows), "complete_typed_readback": True,
                "model_or_candidate_replay": False}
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
        if self.pending is not None: raise OSError("Incomplete original remains; prefix preserved")
