"""Return-byte retention, separate from the caller's numerical acceptance."""
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_exact(path, raw, *, cap=1 << 20, write=os.write):
    if not isinstance(raw, bytes) or len(raw) > cap:
        raise ValueError("bounded bytes required before opening artifact")
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    try:
        view = memoryview(raw)
        while view:
            count = write(fd, view)
            if not isinstance(count, int) or not 0 < count <= len(view):
                raise OSError("invalid or zero short-write progress")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError("artifact readback differs")
    return identity(raw)


@dataclass(frozen=True)
class RetainedReturn:
    serial: int
    kind: str
    raw: bytes
    metadata: dict
    complete_record: dict


class ReturnPrefix:
    """Private caller-owned evidence, not authentication of a physical operator."""
    def __init__(self, root, binding, *, writer=write_exact, max_return_bytes=65536):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.writer = writer
        self.max_return_bytes = max_return_bytes
        self.binding = binding
        self.returned = 0
        self.completed = 0
        self.accepted = 0
        self.events = 0
        self.records = {}
        self.failures = []
        self.closed = False
        self._write("BINDING.json", json_bytes(binding))

    def _write(self, name, raw, cap=1 << 20):
        return self.writer(self.root / name, raw, cap=cap)

    def _event(self, event, **fields):
        serial = self.events
        self.events += 1
        record = {"event": event, "sequence": serial, **fields}
        self._write("event_%04d.json" % serial, json_bytes(record))
        return record

    def retain(self, kind, context, value, *, describe, capture):
        if self.closed:
            raise RuntimeError("closed return prefix")
        serial = self.returned
        self.returned += 1
        stem = "return_%04d" % serial
        # This event is attempted before description, conversion or validation.
        try:
            self._event("actual_return_observed", serial=serial, kind=kind, context=context)
            metadata = {"serial": serial, "kind": kind, "context": context,
                        "binding": self.binding, "representation": describe(value)}
            metadata_pin = self._write(stem + ".metadata.json", json_bytes(metadata))
            raw = capture(value)
            # The cap is an archive admission check, not a conversion-memory bound.
            raw_pin = self._write(stem + ".returned.bin", raw, cap=self.max_return_bytes)
            complete = {"serial": serial, "kind": kind, "metadata": metadata_pin,
                        "returned_bytes": raw_pin, "validated": False,
                        "bytes_fsynced_and_readback_verified": True}
            self._write(stem + ".complete.json", json_bytes(complete))
            result = RetainedReturn(serial, kind, raw, metadata, complete)
            self.records[serial] = result
            self.completed += 1
            return result
        except BaseException as error:
            failure = {"serial": serial, "kind": kind, "type": type(error).__name__,
                       "message": str(error), "complete_return_record": False}
            self.failures.append(failure)
            try:
                self._event("retention_failed", **failure)
            except BaseException as secondary:
                self.failures.append({"serial": serial, "kind": kind,
                    "type": type(secondary).__name__, "message": str(secondary),
                    "scope": "failure-evidence write also failed"})
            raise

    def accept(self, record):
        if self.closed or self.records.get(record.serial) is not record:
            raise ValueError("return object belongs to this open prefix")
        path = self.root / ("return_%04d.accepted.json" % record.serial)
        self.writer(path, json_bytes({"serial": record.serial, "kind": record.kind,
            "complete": record.complete_record, "post_return_checks_passed": True}), cap=1 << 20)
        self.accepted += 1

    def finish(self, original_counts, outcome):
        if self.closed:
            raise RuntimeError("prefix already closed")
        self.closed = True
        summary = {"schema": "hepta.act2.return-prefix.v1",
                   "binding": self.binding, "observed_returns": self.returned,
                   "complete_return_records": self.completed, "accepted_returns": self.accepted,
                   "retention_failures": list(self.failures), "original_call_counts": dict(original_counts),
                   "caller_outcome": outcome,
                   "unsupported_or_failed_capture_does_not_claim_complete_bytes": True,
                   "hard_kill_or_failed_storage_may_leave_a_partial_final_record": True}
        self._write("SUMMARY.json", json_bytes(summary))
        return summary
