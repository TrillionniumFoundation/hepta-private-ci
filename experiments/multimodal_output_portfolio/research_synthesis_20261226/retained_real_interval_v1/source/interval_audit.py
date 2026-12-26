"""Small append-only exact-proof journal; written and ACKed are distinct."""
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import time
from exact_core import Interval, Limited

RAW_CAP = 64 << 20
RECORD_CAP = 256 << 10
STEP_CAP = 200000
CALL_CAP = 4096


def plain(x):
    if x is None or type(x) in (str, bool, int):
        return x
    if type(x) is float:
        # Saved non-proof metadata/hints retain their actual binary64 words.
        return {"saved_f64_be_hex": struct.pack(">d", x).hex()}
    if type(x) is Fraction:
        if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 131072:
            raise Limited("Exact proof transport bit bound")
        return {"numerator_hex": format(x.numerator, "x"),
                "denominator_hex": format(x.denominator, "x")}
    if type(x) is Interval:
        return {"lo": plain(x.lo), "hi": plain(x.hi)}
    if type(x) in (tuple, list):
        return [plain(v) for v in x]
    if type(x) is dict:
        if all(type(k) is str for k in x):
            return {k: plain(v) for k, v in x.items()}
        return {"typed_mapping_items": [[plain(k), plain(v)] for k, v in x.items()]}
    raise TypeError("Explicit exact proof transport types only")


def encoded(value):
    return (json.dumps(plain(value), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def write_new(path, raw):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:])
            if n <= 0:
                raise OSError("Nonprogressing output write")
            offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError("Complete output readback differs")
    return {"path": str(path), "bytes": len(raw), "sha256": sha256(raw).hexdigest()}


class Audit:
    def __init__(self, root, seconds):
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        self.deadline = time.monotonic() + seconds
        self.fd = os.open(self.root / "PROOF_JOURNAL.jsonl",
                          os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.hash = sha256()
        self.bytes = self.records = self.acks = self.serial = self.steps = 0
        self.previous = "0" * 64
        self.calls = {}
        self.step_roles = {}
        self.closed = False
        self.close_attempted = False

    def check(self):
        if time.monotonic() >= self.deadline:
            raise Limited("Frozen cooperative deadline")
        if self.steps > STEP_CAP or self.serial > CALL_CAP:
            raise Limited("Frozen named work bound")

    def tick(self, role):
        self.steps += 1
        self.step_roles[role] = self.step_roles.get(role, 0) + 1
        self.check()

    def record(self, role, value):
        if self.closed:
            raise OSError("Journal already closed")
        payload = encoded({"sequence": self.records + 1, "role": role,
                           "previous_record_sha256": self.previous, "value": value})
        if len(payload) > RECORD_CAP or self.bytes + len(payload) > RAW_CAP:
            raise Limited("Proof journal record/total cap; actual tail is preserved")
        offset = 0
        while offset < len(payload):
            n = os.write(self.fd, payload[offset:])
            if n <= 0:
                raise OSError("Nonprogressing proof append")
            actual = payload[offset:offset+n]
            self.hash.update(actual); self.bytes += n; offset += n
        self.records += 1
        self.previous = sha256(payload).hexdigest()

    def call(self, role, request, function):
        self.serial += 1
        number = self.serial
        count = self.calls.setdefault(role, {"requested": 0, "attempted": 0,
            "returned": 0, "exceptions": 0, "returned_recorded": 0})
        count["requested"] += 1
        self.record("REQUEST", {"call_id": number, "operation": role, "request": request})
        try:
            self.check()
            count["attempted"] += 1
            value = function()
        except BaseException as error:
            count["exceptions"] += 1
            self.record("EXCEPTION", {"call_id": number, "operation": role,
                "type": type(error).__name__, "message": str(error),
                "named_steps": self.steps})
            raise
        count["returned"] += 1
        # No deadline check between actual return and complete return append.
        self.record("RETURN_BEFORE_ASSERT", {"call_id": number, "operation": role,
                                            "return": value})
        count["returned_recorded"] += 1
        return value

    def flush(self, reason):
        # Finalization is attempted even after a cooperative boundary failure.
        os.fsync(self.fd)
        path = self.root / "PROOF_JOURNAL.jsonl"
        h, length = sha256(), 0
        with path.open("rb") as handle:
            while True:
                part = handle.read(1 << 20)
                if not part:
                    break
                h.update(part); length += len(part)
        if length != self.bytes or h.hexdigest() != self.hash.hexdigest():
            raise OSError("Whole written proof prefix readback differs")
        self.acks += 1
        return write_new(self.root / ("ACK_%03d.json" % self.acks), encoded({
            "schema": "ndu.rational-interval.prefix-ack.v1", "reason": reason,
            "records": self.records, "bytes": length, "sha256": h.hexdigest(),
            "previous_record_sha256": self.previous,
            "scope": "Actual whole-prefix fsync plus complete readback; appends alone are not ACKs"}))

    def counts(self):
        return {"logical_calls": self.serial, "calls": self.calls,
                "named_integer_steps": self.steps, "step_roles": self.step_roles,
                "records": self.records, "written_bytes": self.bytes,
                "acknowledged_prefixes": self.acks,
                "integer_step_scope": "Explicit Taylor terms/tail/squares/reciprocal; not a count of every Python integer operation"}

    def close(self):
        if self.close_attempted:
            raise OSError("Close is attempted once; no automatic retry")
        self.close_attempted = True
        try:
            ack = self.flush("FINAL_CLOSE")
        finally:
            os.close(self.fd)
            self.closed = True
        return ack
