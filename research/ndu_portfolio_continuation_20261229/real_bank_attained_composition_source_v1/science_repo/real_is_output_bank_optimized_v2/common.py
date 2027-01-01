"""Bounded source/data observation and the original caller-owned Work."""
import hashlib
import json
import os
from pathlib import Path
import stat
import resource
import sys
from time import monotonic_ns, process_time_ns

from h36_p256_fixed_family_v1.inherited_work import Work
from .contract import need, identifier, TRACE_BYTES, TRACE_FILES

STAGES = frozenset(("entry", "request", "source", "source_manifest", "private_file",
    "private_manifest", "types", "model_load", "parameters", "edit", "inputs",
    "binding", "fresh_run", "create_run", "register", "setup", "initialize",
    "readout", "close", "actual_model", "actual_result", "owner_read",
    "owner_rows", "owner_decode", "score", "bank_encode", "edit_encode",
    "receipt_encode", "record", "final_identity", "return", "continuity"))
MAX_STEPS = 1024


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def parse_canonical(raw, cap):
    need(type(raw) is bytes and 0 < len(raw) <= cap, "CANONICAL_BODY_CAP")
    value = json.loads(raw.decode("ascii"))
    need(canonical(value) == raw, "CANONICAL_BODY")
    return value


class Meter:
    def __init__(self, work, trace, inputs):
        need(type(trace) is dict and not trace, "FRESH_BANK_TRACE")
        self.work, self.trace = work, trace
        trace.update(inputs=inputs, work=work, operations=[], originals=[],
            original_bytes=0, primary=None, primary_traceback=None, secondary=[],
            secondary_overflow=False, provisional=None, returned=False,
            last_value=None, owner_state="NOT_CREATED", model_attempts=0,
            model_returns=0, actual_results=[], source_passes=[], phase="ENTRY")
        try:
            need(type(work) is Work, "ORIGINAL_CALLER_WORK")
            need(type(work.limit) is int and 0 <= work.limit <= 100000000
                 and type(work.units) is int and 0 <= work.units <= work.limit
                 and all(type(x) is int and 0 <= x < 1 << 63
                         for x in (work.calls, work.attempted_units, work.started_ns))
                 and type(work.deadline_ns) is int
                 and work.deadline_ns.bit_length() <= 63
                 and work.deadline_ns - work.started_ns <= 300000000000
                 and type(work.expired) is bool, "FINITE_SHARED_WORK_STATE")
            need(type(work.by_kind) is dict and len(work.by_kind) <= 256
                 and type(work.library_observed) is dict
                 and len(work.library_observed) <= 16, "FINITE_SHARED_WORK_MAPS")
            for mapping in (work.by_kind, work.library_observed):
                need(all(type(k) is str and 0 < len(k) <= 128
                         and type(v) is int and 0 <= v < 1 << 63
                         for k, v in mapping.items()), "FINITE_SHARED_WORK_FIELD")
            need(sum(work.by_kind.values()) == work.units, "NO_WORK_REFUND")
            need(type(work.secondary) is list and len(work.secondary) <= 16
                 and all(type(v) is str and len(v) <= 128
                         for v in work.secondary), "WORK_SECONDARY_CAP")
            trace["entry_units_before"] = work.units
            self.step("entry", 98304, lambda: self._entry())
        except BaseException as error:
            self.fail(error)
            raise

    def _entry(self):
        need(sys.platform.startswith("linux") and sys.byteorder == "little",
             "LINUX_LITTLE_ENDIAN_BANK_PROFILE")
        self.trace["process_peak_rss_kib_before"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        self.trace["work_before"] = self.work.snapshot()
        need(len(canonical(self.trace["work_before"])) <= 65536,
             "WORK_BEFORE_BYTES")
        self.trace["work_binding"] = (self.work.limit, self.work.deadline_ns,
                                       self.work.started_ns)
        self.trace["library_before"] = self.work._before()

    def fail(self, error):
        t = self.trace
        if t["primary"] is None:
            t["primary"], t["primary_traceback"] = error, error.__traceback__
        elif error is not t["primary"]:
            try:
                if len(t["secondary"]) < 32:
                    t["secondary"].append((error, error.__traceback__))
                else:
                    t["secondary_overflow"] = True
            except BaseException:
                t["secondary_overflow"] = True

    def step(self, kind, units, function):
        need(kind in STAGES and type(units) is int and 1 <= units <= 32 << 20,
             "FIXED_BANK_CHARGE")
        need(len(self.trace["operations"]) < MAX_STEPS, "BANK_OPERATION_CAP")
        name = "real_is_bank." + kind
        need(name in self.work.by_kind or len(self.work.by_kind) < 256,
             "SHARED_WORK_KIND_CAP")
        row = dict(kind=kind, reserved_units=units, returned=False,
                   wall_ns=None, cpu_ns=None, value=None)
        self.trace["operations"].append(row)
        self.work.check()
        self.work.take(name, units)
        wall, cpu = monotonic_ns(), process_time_ns()
        primary = None
        try:
            value = function()
            row["value"], row["returned"] = value, True
            self.trace["last_value"] = value
            self.work.check()
            return value
        except BaseException as error:
            primary = error
            self.fail(error)
            raise
        finally:
            try:
                row["wall_ns"] = monotonic_ns() - wall
                row["cpu_ns"] = process_time_ns() - cpu
            except BaseException as error:
                if primary is None:
                    self.fail(error)
                    raise
                self.fail(error)

    def record(self, name, raw, cap):
        identifier(name)
        need(type(raw) is bytes and 0 < len(raw) <= cap, "ORIGINAL_RECORD_CAP")
        row = dict(name=name, raw=raw, bytes=len(raw), sha256=None)
        self.trace["pending_original"] = row
        def retain():
            rows = self.trace["originals"]
            need(len(rows) < TRACE_FILES
                 and all(r["name"] != name for r in rows)
                 and self.trace["original_bytes"] + len(raw) <= TRACE_BYTES,
                 "BANK_ORIGINAL_RETENTION")
            row["sha256"] = digest(raw)
            rows.append(row)
            self.trace["original_bytes"] += len(raw)
            return row["sha256"]
        key = self.step("record", len(raw), retain)
        self.trace["pending_original"] = None
        return key

    def encode(self, kind, name, value, cap):
        def build():
            self.trace["pending_document"] = value
            raw = canonical(value)
            self.trace["pending_encoded"] = raw
            need(0 < len(raw) <= cap, "ENCODED_BANK_BODY")
            return raw
        raw = self.step(kind, cap, build)
        self.record(name, raw, cap)
        return raw

    def finish(self, value):
        self.trace["provisional"] = value
        def done():
            need((self.work.limit, self.work.deadline_ns, self.work.started_ns)
                 == self.trace["work_binding"], "UNCHANGED_WORK_AND_DEADLINE")
            need(self.work._before() == self.trace["library_before"],
                 "NO_NDU_SOLVER_CALLS")
            self.trace["provisional"] = value
            self.trace["work_after"] = self.work.snapshot()
            self.trace["process_peak_rss_kib_after"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            return value
        value = self.step("return", 65536, done)
        self.trace["returned"] = True
        return value


def close_preserving(close, primary, m):
    try:
        close()
    except BaseException as error:
        m.fail(error)
        if primary is None:
            raise


def read_file(path, cap, m, kind, expected_sha=None, expected_bytes=None):
    path = Path(path)
    need(type(cap) is int and 0 < cap <= 4 << 20, "FILE_CAP")
    row = dict(path=str(path), bytes=None, sha256=None, raw=None)
    m.trace["pending_file"] = row
    def perform():
        fd, primary = None, None
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= cap,
                 "REGULAR_BOUNDED_FILE")
            if expected_bytes is not None:
                need(before.st_size == expected_bytes, "EXPECTED_FILE_SIZE")
            pieces, count = [], 0
            while count <= before.st_size:
                m.work.check()
                part = os.read(fd, min(65536, before.st_size + 1 - count))
                if not part:
                    break
                pieces.append(part)
                count += len(part)
            raw = b"".join(pieces)
            row["raw"], row["bytes"] = raw, len(raw)
            after = os.fstat(fd)
            attrs = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
            need(len(raw) == before.st_size and all(
                getattr(before, k) == getattr(after, k) for k in attrs),
                "STABLE_FILE_READ")
            row["file_identity"] = tuple(getattr(after, k) for k in attrs)
            row["sha256"] = digest(raw)
            need(expected_sha is None or row["sha256"] == expected_sha,
                 "EXPECTED_FILE_SHA")
            return raw
        except BaseException as error:
            primary = error
            m.fail(error)
            raise
        finally:
            if fd is not None:
                close_preserving(lambda: os.close(fd), primary, m)
    return m.step(kind, 2 * cap + 256, perform)
