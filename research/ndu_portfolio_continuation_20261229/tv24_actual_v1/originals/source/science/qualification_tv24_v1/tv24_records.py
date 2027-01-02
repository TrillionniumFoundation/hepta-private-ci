"""Bounded exact originals; one shared deadline and create-only retention."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import traceback

FILE_CAP = 512 * 1024
TOTAL_CAP = 8 * 1024 * 1024
FILES_CAP = 128
FAILURE_RESERVE = 1024 * 1024
__all__ = ["Clock", "Writer", "RunDeadline", "DriverBudget", "encode", "exception_record"]


class RunDeadline(TimeoutError):
    pass


class DriverBudget(RuntimeError):
    pass


class Clock:
    def __init__(self, started_ns):
        self.started_ns = started_ns
        self.deadline_ns = started_ns + 30_000_000_000
        self.expired = False

    def check(self):
        if self.expired or time.monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise RunDeadline("fixed shared 30-second scientific deadline")


def encode(value, depth=0):
    if depth > 32:
        raise ValueError("exact artifact depth cap")
    if value is None or type(value) is bool:
        return value
    if type(value) is int:
        if abs(value).bit_length() > 8192:
            raise ValueError("exact artifact integer cap")
        return (value if abs(value) < (1 << 53)
                else {"$integer": str(value)})
    if type(value) is Fraction:
        if max(abs(value.numerator).bit_length(),
               value.denominator.bit_length()) > 8192:
            raise ValueError("exact artifact fraction cap")
        return {"$fraction": [str(value.numerator), str(value.denominator)]}
    if type(value) is str:
        if len(value) > FAILURE_RESERVE:
            raise ValueError("artifact string cap")
        return value
    if type(value) in (tuple, list):
        if len(value) > 4096:
            raise ValueError("artifact sequence cap")
        items = [encode(item, depth + 1) for item in value]
        return {"$tuple": items} if type(value) is tuple else items
    if type(value) is dict:
        if (len(value) > 2048 or any(type(key) is not str or len(key) > 128
                                   or key.startswith("$") for key in value)):
            raise ValueError("artifact mapping cap or reserved exact tag")
        return {key: encode(item, depth + 1) for key, item in value.items()}
    raise TypeError("unrecognized original type: " + type(value).__name__)


def decode(value, depth=0):
    if depth > 32:
        raise ValueError("saved exact artifact depth cap")
    if type(value) is list:
        if len(value) > 4096:
            raise ValueError("saved exact artifact sequence cap")
        return [decode(item, depth + 1) for item in value]
    if type(value) is dict:
        if set(value) == {"$integer"}:
            text = value["$integer"]
            if type(text) is not str or len(text) > 2468:
                raise ValueError("bounded integer original required")
            result = int(text)
            if abs(result).bit_length() > 8192:
                raise ValueError("saved integer bit cap")
            return result
        if set(value) == {"$fraction"}:
            pair = value["$fraction"]
            if (type(pair) is not list or len(pair) != 2
                    or any(type(item) is not str or len(item) > 2468 for item in pair)):
                raise ValueError("bounded rational original required")
            numerator, denominator = map(int, pair)
            if (denominator <= 0 or max(abs(numerator).bit_length(),
                                       denominator.bit_length()) > 8192):
                raise ValueError("saved rational bit cap")
            return Fraction(numerator, denominator)
        if set(value) == {"$tuple"}:
            items = decode(value["$tuple"], depth + 1)
            if type(items) is not list:
                raise ValueError("saved tuple items")
            return tuple(items)
        if (len(value) > 2048 or any(type(key) is not str or key.startswith("$")
                                   for key in value)):
            raise ValueError("saved mapping cap")
        return {key: decode(item, depth + 1) for key, item in value.items()}
    if value is None or type(value) in (bool, int, str):
        return value
    raise TypeError("saved exact artifact type")


def exception_record(error):
    def one(item):
        return dict(type=type(item).__name__, module=type(item).__module__,
            message=str(item), traceback="".join(traceback.format_exception(
                type(item), item, item.__traceback__)))
    record = one(error)
    secondary = getattr(error, "ndu_retention_secondary", None)
    record["retention_secondary"] = None if secondary is None else one(secondary)
    record["attached_partial_fields"] = [name for name in
        ("ndu_tv_law_work", "ndu_tv_reference_work") if hasattr(error, name)]
    record["full_partial_location"] = "containing outcome.work or partial_work; failed.extra.active_*"
    return record


def _key(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def _artifact_cap(name):
    fixed = {"SOURCE_BEFORE.json": 128 * 1024, "SOURCE_AFTER.json": 128 * 1024,
        "SOURCE_AFTER_FAILURE.json": 128 * 1024, "ENVIRONMENT.json": 8 * 1024,
        "FIXTURE_SPECIFICATIONS.json": 64 * 1024, "CANDIDATE_SEAL.json": 16 * 1024,
        "REFERENCE_SUMMARY.json": 16 * 1024, "QUALIFICATION.json": 16 * 1024,
        "ORIGINALS.json": 64 * 1024, "COMPLETE.json": 4 * 1024,
        "FAILED.json": FAILURE_RESERVE}
    if name in fixed:
        return fixed[name]
    public = {"P%02d" % index for index in range(1, 11)}
    public.update("R%02d" % index for index in range(1, 15))
    for suffix, bound in (("_INTENT.json", 16 * 1024), ("_OUTCOME.json", 64 * 1024)):
        if name.endswith(suffix) and name[:-len(suffix)] in public:
            return bound
    for index in range(1, 11):
        prefix = "P%02d" % index
        if name == prefix + "_REFERENCE_INTENT.json":
            return 16 * 1024
        if name == prefix + "_REFERENCE_OUTCOME.json":
            return (384 if index == 10 else 16) * 1024
        if index < 10 and name in {prefix + "_VERTICES_%02d.json" % batch
                                  for batch in range(13)}:
            return 64 * 1600 + 1024
    raise ValueError("artifact outside the frozen exact filename families")


class Writer:
    def __init__(self, out, clock):
        self.out, self.clock = Path(out), clock
        self.out.mkdir(parents=False, exist_ok=False)
        self.saved, self.attempts, self.secondary = [], [], []
        self.attempt_names = set()
        self.reserved_bytes = 0
        self.unrecorded_secondary = 0
        self.pending, self.first_error = None, None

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
        try:
            if deadline:
                self.clock.check()
            if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", name)
                    or name in self.attempt_names):
                raise ValueError("new artifact name required; no attempted path retry")
            emergency = name == "FAILED.json"
            count_cap = FILES_CAP if emergency else FILES_CAP - 1
            if len(self.attempts) >= count_cap:
                raise RuntimeError("artifact count including failure reserve")
            self.attempt_names.add(name)
            attempt = dict(path=name, phase="SERIALIZING", bytes=None, sha256=None,
                complete=False, closed=False, prefix_bytes=None, prefix_is_final=False)
            self.attempts.append(attempt)
            data = (json.dumps(encode(value), sort_keys=True, ensure_ascii=True,
                allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
            file_cap = min(_artifact_cap(name), FAILURE_RESERVE if emergency else FILE_CAP)
            byte_cap = TOTAL_CAP if emergency else TOTAL_CAP - FAILURE_RESERVE
            if len(data) > file_cap or self.reserved_bytes + len(data) > byte_cap:
                raise RuntimeError("artifact byte capacity including failure reserve")
            pin = dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            attempt.update(pin, phase="RESERVED")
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
                try:
                    attempt["prefix_bytes"] = (self.out / name).stat().st_size
                except BaseException as error:
                    self.note_secondary("partial_prefix_stat", error)
                raise primary[0].with_traceback(primary[1])
            self.read(pin, deadline=False)
            attempt.update(phase="CLOSED_AND_READ_BACK", complete=True,
                           prefix_bytes=len(data), prefix_is_final=True)
            self.saved.append(pin)
            if deadline:
                self.clock.check()
            self.pending = None
            return pin
        except BaseException as error:
            if self.first_error is None and not isinstance(error, RunDeadline):
                self.first_error = error
            raise

    def read(self, pin, *, deadline=True):
        if deadline:
            self.clock.check()
        if (type(pin["bytes"]) is not int or not 0 <= pin["bytes"] <= FAILURE_RESERVE
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", pin["path"])):
            raise ValueError("bounded saved original pin")
        path = self.out / pin["path"]
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        primary = None
        try:
            before = os.fstat(descriptor)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise ValueError("saved original regular private inode required")
            raw = bytearray()
            while len(raw) <= pin["bytes"]:
                block = os.read(descriptor, min(65536, pin["bytes"] + 1 - len(raw)))
                if not block:
                    break
                raw.extend(block)
            after = os.fstat(descriptor)
        except BaseException as error:
            primary = (error, error.__traceback__)
        finally:
            try:
                os.close(descriptor)
            except BaseException as error:
                if primary is None:
                    primary = (error, error.__traceback__)
                else:
                    self.note_secondary("original_read_close", error)
        if primary is not None:
            raise primary[0].with_traceback(primary[1])
        current = path.lstat()
        if (len({_key(item) for item in (before, after, current)}) != 1
                or len(raw) != pin["bytes"]
                or hashlib.sha256(raw).hexdigest() != pin["sha256"]):
            raise AssertionError("saved original identity changed")
        result = decode(json.loads(raw))
        if deadline:
            self.clock.check()
        return result

    def fail(self, error, extra):
        pending = self.pending
        report = dict(phase_complete=False, primary=exception_record(error),
            first_artifact_error=(None if self.first_error is None
                                  else exception_record(self.first_error)),
            pending_original=pending, saved=list(self.saved),
            write_attempts=list(self.attempts), reserved_bytes=self.reserved_bytes,
            extra=extra, secondary=[dict(stage=stage, error=exception_record(item))
                                   for stage, item in self.secondary],
            secondary_unrecorded=self.unrecorded_secondary,
            prefix_observations_do_not_establish_complete_execution=True)
        try:
            self.save("FAILED.json", report, deadline=False)
        except BaseException as failure:
            try:
                fallback = dict(status="FAILED_EVIDENCE_WRITE", report=report,
                    evidence_write_error=exception_record(failure),
                    full_report_in_this_stream=True)
                data = json.dumps(encode(fallback), sort_keys=True, ensure_ascii=True,
                                  allow_nan=False, separators=(",", ":"))
                if len(data.encode("utf-8")) > FAILURE_RESERVE - 65536:
                    data = json.dumps(dict(status="INCOMPLETE_EVIDENCE",
                        full_report_in_this_stream=False, primary_type=type(error).__name__,
                        evidence_error_type=type(failure).__name__,
                        saved_files=len(self.saved), reserved_bytes=self.reserved_bytes),
                        sort_keys=True, separators=(",", ":"))
                print(data, file=sys.stderr, flush=True)
            except BaseException as secondary:
                self.note_secondary("emergency_stderr", secondary)
