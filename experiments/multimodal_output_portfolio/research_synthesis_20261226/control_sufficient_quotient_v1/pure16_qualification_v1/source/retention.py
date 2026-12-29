"""Bounded complete typed journal, with actual return before semantic checks."""
import dataclasses
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import time
import traceback


RECORD_CAP = 65536
JOURNAL_CAP = 2 * 1024 * 1024
RECORD_COUNT_CAP = 128


def plain(x):
    if x is None or type(x) in (bool, str):
        return x
    if type(x) is int:
        if abs(x).bit_length() > 8192:
            raise ValueError("transport integer cap")
        return x
    if type(x) is Fraction:
        if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 8192:
            raise ValueError("transport Fraction cap")
        return {"kind": "Fraction", "numerator_hex": hex(x.numerator),
                "denominator_hex": hex(x.denominator)}
    if type(x) is tuple:
        return {"kind": "tuple", "items": [plain(v) for v in x]}
    if type(x) is list:
        return [plain(v) for v in x]
    if type(x) is dict and all(type(k) is str for k in x):
        return {k: plain(v) for k, v in sorted(x.items())}
    if (dataclasses.is_dataclass(x) and type(x).__module__ == "quotient_error_bounds"
            and type(x).__name__ in ("Law", "Driver")):
        return {"kind": type(x).__name__,
                "fields": {f.name: plain(getattr(x, f.name)) for f in dataclasses.fields(x)}}
    raise TypeError("unsupported transport type: " + type(x).__name__)


def encode(x):
    return (json.dumps(plain(x), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def write_new(path, x, cap):
    data = encode(x)
    if len(data) > cap:
        raise ValueError("control file byte cap")
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(data):
            done = os.write(fd, data[offset:])
            if done <= 0:
                raise OSError("nonpositive write")
            offset += done
        os.fsync(fd)
    finally:
        os.close(fd)
    if Path(path).read_bytes() != data:
        raise OSError("control full readback differs")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class Journal:
    def __init__(self, output):
        self.path = Path(output) / "RETURNS.jsonl"
        self.fd = os.open(str(self.path), os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.seq, self.written, self.retained = 0, 0, 0
        self.previous = "0" * 64
        self.pending = None
        self.closed = False

    def save(self, event, payload):
        self.pending = {"seq": self.seq + 1, "event": event,
                        "previous_sha256": self.previous, "payload": plain(payload)}
        data = encode(self.pending)
        if len(data) > RECORD_CAP or self.written + len(data) > JOURNAL_CAP:
            raise ValueError("journal byte cap")
        if self.seq + 1 > RECORD_COUNT_CAP:
            raise ValueError("journal count cap")
        start = self.written
        offset = 0
        while offset < len(data):
            done = os.write(self.fd, data[offset:])
            if done <= 0:
                raise OSError("nonpositive journal write")
            offset += done
            self.written += done
        os.fsync(self.fd)
        if os.pread(self.fd, len(data), start) != data:
            raise OSError("journal record readback differs")
        self.seq += 1
        self.retained += 1
        self.previous = hashlib.sha256(data).hexdigest()
        self.pending = None

    def close(self):
        if not self.closed:
            self.closed = True
            try:
                os.fsync(self.fd)
            finally:
                os.close(self.fd)

    def verify_complete(self):
        raw = self.path.read_bytes()
        if len(raw) != self.written or len(raw) > JOURNAL_CAP or not raw.endswith(b"\n"):
            raise ValueError("journal complete-byte mismatch")
        previous = "0" * 64
        events = {}
        lines = raw.splitlines(keepends=True)
        for index, line in enumerate(lines, 1):
            value = json.loads(line)
            if value["seq"] != index or value["previous_sha256"] != previous:
                raise ValueError("journal chain mismatch")
            if encode(value) != line:
                raise ValueError("journal canonical encoding mismatch")
            previous = hashlib.sha256(line).hexdigest()
            events[value["event"]] = events.get(value["event"], 0) + 1
        if len(lines) != self.seq or self.retained != self.seq or previous != self.previous:
            raise ValueError("journal sequence mismatch")
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                "records": len(lines), "events": events, "tail_sha256": previous}


class Meter:
    def __init__(self, journal, started_ns):
        self.journal, self.started_ns = journal, started_ns
        self.case = None
        self.counts = dict(requested=0, attempted=0, returned=0, exceptions=0,
                           retained_returns=0, retained_exceptions=0)

    def check(self):
        if time.monotonic_ns() - self.started_ns > 15_000_000_000:
            raise TimeoutError("fixed 15-second cooperative deadline")

    def call(self, label, fn, *args, **kwargs):
        self.check()
        self.counts["requested"] += 1
        call = self.counts["requested"]
        self.journal.save("REQUEST", {
            "case": self.case, "call_id": call, "label": label,
            "function": fn.__module__ + "." + fn.__qualname__,
            "args": args, "kwargs": kwargs})
        self.counts["attempted"] += 1
        try:
            value = fn(*args, **kwargs)
        except Exception as error:
            self.counts["exceptions"] += 1
            self.journal.save("EXCEPTION", {
                "case": self.case, "call_id": call, "label": label,
                "type": type(error).__name__, "args": error.args,
                "traceback": traceback.format_exc()})
            self.counts["retained_exceptions"] += 1
            raise
        self.counts["returned"] += 1
        # No deadline/assertion is inserted between an actual return and retention.
        self.journal.save("RETURN", {
            "case": self.case, "call_id": call, "label": label, "value": value})
        self.counts["retained_returns"] += 1
        return value
