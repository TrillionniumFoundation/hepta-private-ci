"""Create-only bounded retention and first-error preservation."""

import hashlib
import json
import os
from pathlib import Path
import signal
import stat
from time import monotonic_ns
import traceback

from .layout import ALLOWED, FILE_COUNT, TOTAL_BYTES, file_limit


class PhaseDeadline(TimeoutError):
    pass


class Phase:
    def __init__(self):
        self.started_ns = monotonic_ns()
        self.deadline_ns = self.started_ns + 180_000_000_000
        self.cleanup_deadline_ns = None
        self.expired = False
        self.cleanup_expired = False
        self.closed = False
        self.previous = signal.getsignal(signal.SIGALRM)
        signal.signal(signal.SIGALRM, self.alarm)
        signal.setitimer(signal.ITIMER_REAL, 180)

    def alarm(self, signum, frame):
        if self.closed:
            self.cleanup_expired = True
        else:
            self.expired = True
        raise PhaseDeadline("QUALIFICATION_DEADLINE")

    def check(self):
        now = monotonic_ns()
        if self.closed:
            if self.cleanup_expired or self.cleanup_deadline_ns is None or now >= self.cleanup_deadline_ns:
                self.cleanup_expired = True
                raise PhaseDeadline("CLEANUP_DEADLINE")
        elif self.expired or now >= self.deadline_ns:
            self.expired = True
            raise PhaseDeadline("QUALIFICATION_DEADLINE")

    def start_cleanup(self):
        self.closed = True
        self.cleanup_deadline_ns = min(self.deadline_ns + 30_000_000_000,
                                       monotonic_ns() + 30_000_000_000)
        remaining = self.cleanup_deadline_ns - monotonic_ns()
        if remaining <= 0:
            self.cleanup_expired = True
            raise PhaseDeadline("CLEANUP_DEADLINE")
        signal.setitimer(signal.ITIMER_REAL, remaining / 1_000_000_000)

    def final_check(self):
        self.check()
        if self.expired:
            raise PhaseDeadline("SCIENCE_PREVIOUSLY_EXPIRED")

    def record(self):
        return {"started_ns": self.started_ns, "deadline_ns": self.deadline_ns,
                "cleanup_deadline_ns": self.cleanup_deadline_ns, "expired": self.expired,
                "cleanup_expired": self.cleanup_expired, "closed": self.closed,
                "observed_ns": monotonic_ns()}

    def disarm(self):
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self.previous)


class Failure:
    def __init__(self):
        self.primary = None
        self.stage = None
        self.tb = None
        self.secondary = []
        self.secondary_lost = 0

    def remember(self, stage, error):
        if self.primary is None:
            self.primary, self.stage, self.tb = error, stage, error.__traceback__
        else:
            try:
                if len(self.secondary) < 32:
                    self.secondary.append((stage, error, error.__traceback__))
                else:
                    self.secondary_lost += 1
            except BaseException:
                self.secondary_lost += 1
            try:
                self.primary.add_note("secondary " + stage + ": " + type(error).__name__)
            except BaseException:
                pass

    def attempt(self, stage, function):
        try:
            return function()
        except BaseException as error:
            self.remember(stage, error)
            return None

    def raise_first(self):
        if self.primary is not None:
            raise self.primary.with_traceback(self.tb)

    def record(self):
        def one(stage, error, tb):
            text = "".join(traceback.format_exception(type(error), error, tb))
            return {"stage": stage, "type": type(error).__name__,
                    "traceback": text[:32768], "traceback_truncated": len(text) > 32768}
        return {"primary": None if self.primary is None else one(self.stage, self.primary, self.tb),
                "secondary": [one(*row) for row in self.secondary[:32]],
                "secondary_truncated": self.secondary_lost > 0,
                "secondary_unrecorded": self.secondary_lost}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def decoded(data):
    def pairs(rows):
        out = {}
        for key, value in rows:
            if key in out:
                raise ValueError("DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def no_float(value):
        raise ValueError("JSON_FLOAT")
    return json.loads(data.decode("ascii"), object_pairs_hook=pairs,
                      parse_float=no_float, parse_constant=no_float)


class Store:
    def __init__(self, root, phase):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        self.phase = phase
        self.reserved = {}
        self.identities = {}
        self.io_failures = []

    def write(self, path, data):
        self.phase.check()
        if type(data) is not bytes or len(data) > file_limit(path):
            raise ValueError("FILE_BYTES")
        if path in self.reserved or len(self.reserved) >= FILE_COUNT:
            raise ValueError("CREATE_ONLY")
        if sum(self.reserved.values()) + len(data) > TOTAL_BYTES:
            raise ValueError("TOTAL_BYTES")
        self.reserved[path] = len(data)
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        failed = Failure()
        def write_all():
            offset = 0
            while offset < len(data):
                self.phase.check()
                written = os.write(fd, data[offset:offset + 65536])
                if written <= 0:
                    raise OSError("SHORT_WRITE")
                offset += written
        failed.attempt("write", write_all)
        failed.attempt("fsync", lambda: os.fsync(fd))
        failed.attempt("close", lambda: os.close(fd))
        if failed.primary is not None:
            self.io_failures.append(failed)
            failed.raise_first()
        self.identities[path] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self.phase.check()
        return self.identities[path]

    def json(self, path, value):
        return self.write(path, canonical(value))

    def read(self, path):
        self.phase.check()
        expected = self.identities[path]
        fd = os.open(self.root / path, os.O_RDONLY | os.O_NOFOLLOW)
        failed = Failure()
        chunks, length = [], 0
        def read_all():
            nonlocal length
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size != expected["bytes"]:
                raise ValueError("ORIGINAL_SIZE")
            while True:
                self.phase.check()
                chunk = os.read(fd, min(65536, expected["bytes"] + 1 - length))
                if not chunk:
                    break
                chunks.append(chunk)
                length += len(chunk)
                if length > expected["bytes"]:
                    raise ValueError("ORIGINAL_GREW")
        failed.attempt("read", read_all)
        failed.attempt("read_close", lambda: os.close(fd))
        if failed.primary is not None:
            self.io_failures.append(failed)
            failed.raise_first()
        data = b"".join(chunks)
        if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
            raise ValueError("ORIGINAL_CHANGED")
        self.phase.check()
        return data
