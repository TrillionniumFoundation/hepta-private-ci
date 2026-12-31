"""Complete small-array originals and bounded create-only artifact retention."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
import time
import traceback
import numpy as np

FILE_CAP = 512 * 1024
TOTAL_CAP = 16 * 1024 * 1024
FILES_CAP = 512
FAILURE_RESERVE = 1024 * 1024


class RunDeadline(TimeoutError):
    pass


class RefCheckpointStop(TimeoutError):
    pass


class Clock:
    def __init__(self, started_ns):
        self.started_ns = started_ns
        self.deadline_ns = started_ns + 90_000_000_000
        self.expired = False

    def check(self):
        if self.expired or time.monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise RunDeadline("fixed shared 90-second scientific deadline")


def encode(value, depth=0):
    if depth > 24:
        raise ValueError("artifact nesting cap")
    if value is None or type(value) is bool:
        return value
    if type(value) is int:
        if abs(value).bit_length() > 128:
            raise ValueError("artifact integer cap")
        return value
    if type(value) is str:
        if len(value) > FAILURE_RESERVE:
            raise ValueError("artifact string cap")
        return value
    if type(value) is float:
        return dict(kind="f64", word_be=struct.pack(">d", value).hex(),
                    float_hex=value.hex())
    if type(value) is Fraction:
        return dict(kind="rational", numerator=str(value.numerator),
                    denominator=str(value.denominator))
    if type(value) is np.ndarray:
        if value.dtype != np.dtype("float64") or value.ndim > 4 or value.size > 4096:
            raise ValueError("small float64 original array cap")
        raw = value.tobytes(order="C")
        return dict(kind="array", dtype=value.dtype.str, shape=list(value.shape),
                    order="C", bytes=len(raw), data_hex=raw.hex(),
                    sha256=hashlib.sha256(raw).hexdigest())
    if is_dataclass(value) and not isinstance(value, type):
        return dict(kind="dataclass",
            type=type(value).__module__ + "." + type(value).__name__,
            fields={f.name: encode(getattr(value, f.name), depth + 1) for f in fields(value)})
    if type(value) in (tuple, list):
        if len(value) > 4096:
            raise ValueError("artifact sequence cap")
        return [encode(x, depth + 1) for x in value]
    if type(value) is dict:
        if len(value) > 2048 or any(type(k) is not str or len(k) > 128 for k in value):
            raise ValueError("artifact mapping cap")
        return {k: encode(v, depth + 1) for k, v in value.items()}
    raise TypeError("unrecognized original type: " + type(value).__name__)


def _exception_one(error):
    return dict(type=type(error).__name__, module=type(error).__module__,
        message=str(error),
        traceback="".join(traceback.format_exception(type(error), error, error.__traceback__)),
        retention_failure=bool(getattr(error, "ndu_retention_failure", False)))


def exception_record(error):
    record = _exception_one(error)
    secondary = getattr(error, "ndu_retention_secondary", None)
    record["retention_secondary"] = (None if secondary is None else _exception_one(secondary))
    for key in ("ndu_work", "ndu_partial", "ndu_reference_partial_work"):
        if hasattr(error, key):
            record[key] = getattr(error, key)
    return record


class Writer:
    def __init__(self, out, clock):
        self.out, self.clock = Path(out), clock
        self.out.mkdir(parents=False, exist_ok=False)
        self.saved, self.attempts, self.secondary = [], [], []
        self.reserved_bytes = 0
        self.unrecorded_secondary = 0
        self.pending = None
        self.first_error = None

    def note_secondary(self, stage, error):
        try:
            if len(self.secondary) < 16:
                self.secondary.append((stage, error))
            else:
                self.unrecorded_secondary += 1
        except BaseException:
            self.unrecorded_secondary += 1

    def save(self, name, value, *, deadline=True):
        self.pending = dict(path=name, value=value)
        if deadline:
            self.clock.check()
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", name)
                or any(x["path"] == name for x in self.attempts)):
            raise ValueError("new bounded artifact name required; attempted paths cannot be retried")
        data = (json.dumps(encode(value), sort_keys=True, ensure_ascii=True,
                           allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
        emergency = name == "FAILED.json"
        file_cap = FAILURE_RESERVE if emergency else FILE_CAP
        byte_cap = TOTAL_CAP if emergency else TOTAL_CAP - FAILURE_RESERVE
        count_cap = FILES_CAP if emergency else FILES_CAP - 1
        if (len(data) > file_cap or len(self.attempts) >= count_cap
                or self.reserved_bytes + len(data) > byte_cap):
            raise RuntimeError("artifact capacity including failure reserve")
        pin = dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        attempt = dict(pin, phase="RESERVED", complete=False, closed=False,
                       prefix_bytes=None, prefix_is_final=False)
        self.attempts.append(attempt)
        self.reserved_bytes += len(data)
        file, primary = None, None
        try:
            file = (self.out / name).open("xb")
            attempt["phase"] = "OPENED"
            if file.write(data) != len(data):
                raise OSError("short artifact write")
            attempt["phase"] = "WRITTEN"
            file.flush()
            attempt["phase"] = "FLUSHED"
            os.fsync(file.fileno())
            attempt["phase"] = "SYNCED"
        except BaseException as error:
            primary = (error, error.__traceback__)
        finally:
            if file is not None:
                try:
                    file.close()
                    attempt["closed"] = True
                except BaseException as error:
                    if primary is None:
                        primary = (error, error.__traceback__)
                    else:
                        self.note_secondary("artifact_close", error)
        if primary is not None:
            if self.first_error is None:
                self.first_error = primary[0]
            try:
                attempt["prefix_bytes"] = (self.out / name).stat().st_size
            except BaseException as error:
                self.note_secondary("partial_prefix_stat", error)
            raise primary[0].with_traceback(primary[1])
        attempt.update(phase="CLOSED_COMPLETE", complete=True, prefix_bytes=len(data))
        self.saved.append(pin)
        if deadline:
            self.clock.check()
        self.pending = None
        return pin

    def read(self, pin):
        raw = (self.out / pin["path"]).read_bytes()
        if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise AssertionError("saved original identity changed")
        return json.loads(raw)

    def fail(self, error, extra):
        first = error
        pending = self.pending
        report = dict(phase_complete=False, first_error=exception_record(first),
            first_artifact_error=(None if self.first_error is None
                                  else exception_record(self.first_error)),
            terminal_error=exception_record(error), pending_original=pending,
            saved=list(self.saved), write_attempts=list(self.attempts),
            reserved_bytes=self.reserved_bytes, extra=extra,
            secondary=[dict(stage=s, error=exception_record(e)) for s, e in self.secondary],
            secondary_unrecorded=self.unrecorded_secondary,
            prefix_observations_are_not_final=True)
        try:
            self.save("FAILED.json", report, deadline=False)
        except BaseException as failure:
            print(json.dumps(encode(dict(report=report,
                evidence_write_error=exception_record(failure))), sort_keys=True,
                ensure_ascii=True, allow_nan=False), file=sys.stderr, flush=True)
