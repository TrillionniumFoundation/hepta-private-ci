"""Closed, bounded progress frames on the original Worker stderr stream.

A write to this pipe is not a durable receipt. Only the original process owner
can attest output completeness/durability. An intent without a return remains
an unresolved attempt, never an assertion that no entry occurred.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
import stat
import time

from .hia_agent_store import AgentRejected
from .hia_evaluation_window import MAX_NS, secondary

MAX_EVENTS = 6000
MAX_BYTES = 448 * 1024
ENTRY_BYTES = 80
MAX_FRAME_BYTES = 4096


def _uint(value, maximum):
    if type(value) is not int or not 0 <= value <= maximum:
        raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "invalid bounded progress field", retry_action="stop")
    return value


def _wire(value):
    raw = json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"
    if len(raw) > MAX_FRAME_BYTES:
        raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "progress frame exceeds 4096 bytes", retry_action="stop")
    return raw


def _write(fd, raw):
    # No buffering or background writer; a blocked write remains within the
    # existing supervisor's hard timeout. Never reopen a path or another job.
    offset = 0
    while offset < len(raw):
        size = os.write(fd, raw[offset:])
        if type(size) is not int or not 1 <= size <= len(raw) - offset:
            raise OSError("progress write made no progress")
        offset += size


def _entry_raw(sequence, stage, kind, case, iteration):
    raw = _wire(["HIAE1", sequence, stage, kind, case, iteration,
                 _uint(time.monotonic_ns(), MAX_NS)])
    if len(raw) > ENTRY_BYTES:
        raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "entry frame exceeds reserved bytes", retry_action="stop")
    return raw


class Progress:
    """One parent-owned reservation ledger for the whole original evaluation."""

    def __init__(self, fd, request_sha256, window):
        self.fd = _uint(fd, (1 << 20) - 1)
        info = os.fstat(fd)
        if not stat.S_ISFIFO(info.st_mode):
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "original stderr pipe required", retry_action="stop")
        if (type(request_sha256) is not str or len(request_sha256) != 64
                or any(c not in "0123456789abcdef" for c in request_sha256)):
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "invalid request digest", retry_action="stop")
        self.sequence = 0
        self.reserved_bytes = 0
        self.completed_artifacts = []
        self._record(["HIAE1_header", request_sha256, window.job_id,
                      window.parent_pid, window.deadline_ns, MAX_EVENTS, MAX_BYTES])

    def _take(self, events, size):
        if self.sequence + events > MAX_EVENTS or self.reserved_bytes + size > MAX_BYTES:
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS_LIMIT",
                "original progress reservation exhausted before another entry",
                "execution", retry_action="observe_original")
        start = self.sequence
        self.sequence += events
        self.reserved_bytes += size
        return start

    def _record(self, value):
        raw = _wire(value)
        self._take(1, len(raw))
        _write(self.fd, raw)

    def event(self, stage, kind):
        stage, kind = _uint(stage, 15), _uint(kind, 4)
        raw = _entry_raw(self.sequence, stage, kind, -1, -1)
        self._take(1, len(raw))
        _write(self.fd, raw)

    def reserve_batch(self, stage, case_ids, warmup, repetitions, deadline_ns):
        stage = _uint(stage, 15)
        warmup, repetitions = _uint(warmup, 100), _uint(repetitions, 10000)
        if (repetitions < 1 or type(case_ids) not in (tuple, list)
                or not 1 <= len(case_ids) <= 512):
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "invalid original batch shape", retry_action="stop")
        ids = tuple(_uint(x, 511) for x in case_ids)
        if len(set(ids)) != len(ids):
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "repeated original case index", retry_action="stop")
        count = len(ids) * (warmup + repetitions)
        deadline_ns = _uint(deadline_ns, MAX_NS)
        # Reserve all possible intent/return pairs before this batch can enter.
        # Unused reservations after traps/errors are deliberately not refunded.
        start = self._take(2 * count, 2 * count * ENTRY_BYTES)
        self._record(["HIAE1_batch", start, stage, list(ids), warmup, repetitions, deadline_ns])
        return Batch(self, start, stage, ids, warmup, repetitions, deadline_ns)

    def artifact(self, stage, ref):
        if (type(ref) is not dict or set(ref) != {"id", "sha256", "uri"}
                or type(ref["id"]) is not str or len(ref["id"]) != 34 or not ref["id"].startswith("a-")
                or type(ref["sha256"]) is not str or len(ref["sha256"]) != 64
                or type(ref["uri"]) is not str or len(ref["uri"]) != 48
                or not ref["uri"].startswith("hia://artifacts/")
                or any(c not in "0123456789abcdef" for c in ref["id"][2:] + ref["sha256"] + ref["uri"][16:])):
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "invalid retained artifact reference", retry_action="stop")
        if len(self.completed_artifacts) >= 3:
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "too many final artifacts", retry_action="stop")
        self.completed_artifacts.append(dict(ref))
        self._record(["HIAE1_artifact", _uint(stage, 15), ref["id"], ref["sha256"], ref["uri"]])


class Batch:
    """An internal one-use reservation, not an externally supplied capability."""

    def __init__(self, owner, start, stage, ids, warmup, repetitions, deadline):
        self.owner = owner
        self.fd, self.start, self.stage = owner.fd, start, stage
        self.ids, self.warmup, self.repetitions = ids, warmup, repetitions
        self.deadline, self.claimed = deadline, False

    @contextmanager
    def inherited(self, deadline_ns=None):
        if self.claimed:
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "batch reservation cannot be reused", retry_action="stop")
        self.claimed = True
        if deadline_ns is not None:
            self.deadline = min(self.deadline, _uint(deadline_ns, MAX_NS))
        self.owner._record(["HIAE1_cap", self.start, self.stage, self.deadline])
        descriptor = os.dup(self.fd)
        primary = None
        try:
            info = os.fstat(descriptor)
            yield {"schema": "hepta.hia.entry-progress.v1", "fd": descriptor,
                   "device": info.st_dev, "inode": info.st_ino, "parent_pid": os.getpid(),
                   "start": self.start, "stage": self.stage, "case_ids": list(self.ids),
                   "warmup": self.warmup, "repetitions": self.repetitions,
                   "deadline_ns": self.deadline}
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                os.close(descriptor)
            except BaseException as error:
                if primary is None:
                    raise
                secondary(primary, error)


@contextmanager
def inherited_progress(reservation, deadline_ns=None):
    if reservation is None:
        yield None
    elif type(reservation) is Batch:
        with reservation.inherited(deadline_ns) as value:
            yield value
    else:
        raise AgentRejected("E_HIA_EVALUATION_PROGRESS", "internal batch reservation required", retry_action="stop")


class EntryProgress:
    """Child writes only its prepaid finite range, without a fresh ledger."""

    def __init__(self, value, cases, warmup, repetitions):
        required = {"schema", "fd", "device", "inode", "parent_pid", "start",
                    "stage", "case_ids", "warmup", "repetitions", "deadline_ns"}
        if type(value) is not dict or set(value) != required or value["schema"] != "hepta.hia.entry-progress.v1":
            raise ValueError("invalid internal progress binding")
        if type(value["parent_pid"]) is not int or value["parent_pid"] != os.getppid():
            raise ValueError("progress parent changed")
        self.fd = _uint(value["fd"], (1 << 20) - 1)
        info = os.fstat(self.fd)
        if (not stat.S_ISFIFO(info.st_mode) or info.st_dev != value["device"]
                or info.st_ino != value["inode"]):
            raise ValueError("progress descriptor identity changed")
        self.start, self.stage = _uint(value["start"], MAX_EVENTS), _uint(value["stage"], 15)
        self.deadline = _uint(value["deadline_ns"], MAX_NS)
        self.warmup, self.repetitions = _uint(value["warmup"], 100), _uint(value["repetitions"], 10000)
        ids = value["case_ids"]
        if (type(ids) is not list or len(ids) != cases or not 1 <= len(ids) <= 512
                or self.warmup != warmup or self.repetitions != repetitions or repetitions < 1):
            raise ValueError("progress workload differs")
        self.ids = tuple(_uint(x, 511) for x in ids)
        if (len(set(self.ids)) != len(self.ids)
                or self.start + 2 * len(ids) * (warmup + repetitions) > MAX_EVENTS):
            raise ValueError("progress reservation differs")
        self.used, self.pending = 0, None

    def begin(self, case, iteration):
        case = _uint(case, len(self.ids) - 1)
        iteration = _uint(iteration, self.warmup + self.repetitions - 1)
        ordinal = case * (self.warmup + self.repetitions) + iteration
        if self.pending is not None or ordinal != self.used:
            raise ValueError("entry attempt order differs")
        if time.monotonic_ns() >= self.deadline:
            raise TimeoutError("original entry deadline expired")
        self.pending = (case, iteration)
        _write(self.fd, _entry_raw(self.start + 2 * ordinal, self.stage, 3, self.ids[case], iteration))
        # Progress I/O also consumes this cap. The retained intent remains
        # unresolved if no time remains to enter after writing it.
        if time.monotonic_ns() >= self.deadline:
            raise TimeoutError("original entry deadline expired after intent write")

    def returned(self):
        if self.pending is None:
            raise ValueError("entry return without attempt")
        case, iteration = self.pending
        _write(self.fd, _entry_raw(self.start + 2 * self.used + 1, self.stage, 4, self.ids[case], iteration))
        self.pending = None
        self.used += 1
