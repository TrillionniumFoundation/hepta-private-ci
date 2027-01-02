"""Create-only records for the fixed replay; no model or Tensor import here."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import time
from saved_tensor_io import identity, read_pinned, exact_json

FILE_CAP = 4 * 1024 * 1024
BINARY_TOTAL_CAP = 32 * 1024 * 1024
EVENT_CAP = 2 * 1024 * 1024


def failure(error):
    message = str(error)
    raw = message.encode("utf-8", "surrogatepass")
    return dict(type=type(error).__name__, module=type(error).__module__,
                message=message[:2048], message_complete=len(message) <= 2048,
                message_characters=len(message), message_utf8_bytes=len(raw),
                message_utf8_sha256=hashlib.sha256(raw).hexdigest())


def keep_error(row, scope, error):
    record = dict(scope=scope, **failure(error))
    if row.get("first_error") is None:
        row["first_error"] = record
    else:
        row.setdefault("secondary_errors", []).append(record)


def secondary(journal, scope, error):
    journal.setdefault("secondary_errors", []).append(dict(scope=scope, **failure(error)))


def close_preserving(fd, primary, journal, scope):
    try:
        os.close(fd)
    except BaseException as error:
        secondary(journal, scope, error)
        if primary is None:
            raise
        primary.add_note(scope + ": " + type(error).__name__)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    require(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
            "exact rational wire")
    n, d = value["numerator_hex"], value["denominator_hex"]
    require(type(n) is str and type(d) is str and len(n) <= 4096 and len(d) <= 4096,
            "bounded rational words")
    a, b = int(n, 16), int(d, 16)
    require(hex(a) == n and hex(b) == d and b > 0, "canonical rational words")
    result = F(a, b)
    require(result.numerator == a and result.denominator == b, "reduced rational")
    return result


def json_document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON field")
            result[key] = value
        return result
    def bad(value):
        raise ValueError("nonfinite JSON: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def write_blob(path, raw, row):
    """The real partial file is never deleted or replaced after a failure."""
    require(type(row) is dict and not row, "fresh binary write record")
    row.update(status="STARTED", path=str(path), bytes_written=0, secondary_errors=[])
    fd = parent = None
    primary = None
    try:
        require(type(raw) is bytes and len(raw) <= FILE_CAP, "bounded binary artifact")
        row["expected"] = identity(raw)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while row["bytes_written"] < len(raw):
            start = row["bytes_written"]
            amount = os.write(fd, raw[start:start + 65536])
            if amount <= 0:
                raise OSError("nonprogressing binary write")
            row["bytes_written"] += amount
        os.fsync(fd)
        row["file_fsync_completed"] = True
        parent = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(parent)
        row["parent_fsync_completed"] = True
        row["readback"] = {}
        actual = read_pinned(path, row["expected"], row["readback"])
        require(actual == raw, "whole binary readback")
        row["status"] = "COMPLETE"
        return row["expected"]
    except BaseException as error:
        primary = error
        row.update(status="FAILED", first_error=failure(error))
        raise
    finally:
        for descriptor, scope in ((parent, "binary_parent_close"), (fd, "binary_close")):
            if descriptor is not None:
                try:
                    close_preserving(descriptor, primary, row, scope)
                except BaseException as error:
                    if primary is None:
                        primary = error
                        row.update(status="FAILED", first_error=failure(error))
                    else:
                        secondary(row, scope, error)
        if primary is not None and row.get("file_fsync_completed"):
            raise primary


class Artifacts:
    def __init__(self, root, report, deadline):
        self.root, self.report, self.deadline = Path(root), report, deadline
        self.event_fd = None
        report.update(events=[], binaries=[], raw_bytes_reserved=0, secondary_errors=[],
                      events_write=dict(status="NOT_ATTEMPTED", bytes_written=0),
                      external_fee_total=None, complete_cost_ledger=False)
        self.event_digest = hashlib.sha256()
        self.event_failed = False
        row = report["events_write"]
        row.update(status="STARTED", path=str(self.root / "EVENTS.jsonl"),
                   prefix_sha256=self.event_digest.hexdigest(), first_error=None,
                   secondary_errors=[])
        self.event_fd = os.open(self.root / "EVENTS.jsonl",
                                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        row["opened"] = True

    def guard(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("fixed machine replay deadline")

    def emit(self, name, payload, allow_late=False):
        if not allow_late:
            self.guard()
        event = dict(index=len(self.report["events"]), name=name,
                     observed_monotonic_ns=time.monotonic_ns(), payload=payload)
        self.report["events"].append(event)
        row = self.report["events_write"]
        try:
            require(not self.event_failed and self.event_fd is not None,
                    "event sink is still usable")
            require(len(self.report["events"]) <= 128, "fixed event count cap")
            raw = (json.dumps(event, default=exact_json, sort_keys=True,
                              separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")
            require(len(raw) <= 131072 and row["bytes_written"] + len(raw) <= EVENT_CAP,
                    "event output capacity")
            offset = 0
            while offset < len(raw):
                amount = os.write(self.event_fd, raw[offset:])
                if amount <= 0:
                    raise OSError("nonprogressing event write")
                self.event_digest.update(raw[offset:offset + amount])
                offset += amount
                row["bytes_written"] += amount
                row["prefix_sha256"] = self.event_digest.hexdigest()
            os.fsync(self.event_fd)
            row["last_complete_event"] = event["index"]
            row["prefix_sha256"] = self.event_digest.hexdigest()
        except BaseException as error:
            self.event_failed = True
            row.update(status="FAILED", prefix_sha256=self.event_digest.hexdigest())
            keep_error(row, "event_emit", error)
            raise

    def record_retention_failure(self, scope, error):
        secondary(self.report, scope, error)

    def binary(self, name, raw):
        self.guard()
        require(type(name) is str and Path(name).name == name and name.endswith(".bin"),
                "fixed binary artifact basename")
        row = dict(name=name, write={}, started_ns=time.monotonic_ns(), raw=raw)
        self.report["binaries"].append(row)
        require(len(self.report["binaries"]) <= 64, "binary artifact count")
        self.report["raw_bytes_reserved"] += len(raw)
        require(self.report["raw_bytes_reserved"] <= BINARY_TOTAL_CAP, "binary total capacity")
        try:
            result = write_blob(self.root / name, raw, row["write"])
            row["pin"] = result
            row.pop("raw")
            return dict(file=name, **result)
        finally:
            row["ended_ns"] = time.monotonic_ns()

    def capture(self, torch, value, name, row):
        row.update(status="CAPTURING", type=type(value).__name__,
                   returned_reference_observed=True, capture_started_ns=time.monotonic_ns())
        require(type(value) is torch.Tensor and value.device.type == "cpu"
                and value.layout is torch.strided and not value.is_conj() and not value.is_neg(),
                "plain CPU Tensor return")
        row.update(shape=list(value.shape), dtype=str(value.dtype), stride=list(value.stride()),
                   logical_bytes=value.numel() * value.element_size(),
                   contiguous_copy_bytes=0 if value.is_contiguous() else value.numel() * value.element_size())
        require(value.dtype == torch.float64 and row["logical_bytes"] <= FILE_CAP,
                "bounded binary64 return")
        raw = value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
        row["returned_raw"] = raw
        row["artifact"] = self.binary(name, raw)
        row.pop("returned_raw")
        row.update(status="RETAINED", capture_ended_ns=time.monotonic_ns())
        return raw

    def close(self, primary=None):
        if self.event_fd is None:
            return
        descriptor, self.event_fd = self.event_fd, None
        row = self.report["events_write"]
        local = primary
        parent = None
        try:
            os.fsync(descriptor)
            parent = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            os.fsync(parent)
            if not self.event_failed:
                row.update(status="COMPLETE", sha256=self.event_digest.hexdigest())
        except BaseException as error:
            self.report["secondary_errors"].append(dict(scope="events_finalize", **failure(error)))
            row.update(status="FAILED", prefix_sha256=self.event_digest.hexdigest())
            keep_error(row, "events_finalize", error)
            if local is None:
                local = error
        finally:
            for fd, scope in ((parent, "events_parent_close"), (descriptor, "events_close")):
                if fd is not None:
                    try:
                        close_preserving(fd, local, self.report, scope)
                    except BaseException as error:
                        if local is None:
                            local = error
                            row.update(status="FAILED", prefix_sha256=self.event_digest.hexdigest())
                            keep_error(row, scope, error)
                        else:
                            secondary(self.report, scope, error)
        if primary is None and local is not None:
            raise local

