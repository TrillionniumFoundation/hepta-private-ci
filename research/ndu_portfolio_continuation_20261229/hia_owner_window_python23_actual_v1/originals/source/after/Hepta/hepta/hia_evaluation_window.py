"""One same-host owner bound; no worker-local renewal of its time budget."""
from __future__ import annotations

import json
import os
import sys
import time

from .hia_agent_store import AgentRejected

ENV = "HEPTA_HIA_EVALUATION_DEADLINE_V1"
FLAG = "--hia-evaluate-window-v1"
MAX_NS = (1 << 63) - 1
CLEANUP_NS = 5_000_000_000
FINALIZE_NS = 5_000_000_000


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise AgentRejected("E_HIA_EVALUATION_CLOCK", "invalid bounded clock field", retry_action="stop")
    return value


def secondary(primary, failure):
    """Diagnostic attachment must never replace the original exception."""
    try:
        previous = getattr(primary, "hia_secondary_errors", ())
        if type(previous) is tuple and len(previous) < 4:
            primary.hia_secondary_errors = previous + (failure,)
    except BaseException:
        pass


class EvaluationWindow:
    """A conservative deadline from the existing supervisor, in CLOCK_MONOTONIC."""

    def __init__(self, deadline_ns, job_id, parent_pid):
        info = time.get_clock_info("monotonic")
        if (sys.platform != "linux" or info.implementation != "clock_gettime(CLOCK_MONOTONIC)"
                or not info.monotonic or info.adjustable):
            raise AgentRejected("E_HIA_EVALUATION_CLOCK", "same-kernel Linux monotonic clock required", retry_action="stop")
        self.deadline_ns = _integer(deadline_ns, 1, MAX_NS)
        self.parent_pid = _integer(parent_pid, 1, (1 << 31) - 1)
        if (type(job_id) is not str or not 1 <= len(job_id) <= 128
                or any(not (c.isascii() and (c.isalnum() or c in "_.-")) for c in job_id)):
            raise AgentRejected("E_HIA_EVALUATION_CLOCK", "invalid original job binding", retry_action="stop")
        self.job_id = job_id
        self.context_wall_ns = None
        self.bound_ns = self.deadline_ns
        self.check_final()

    @classmethod
    def from_environment(cls):
        raw = os.environ.get(ENV)
        if type(raw) is not str or len(raw) > 512 or len(raw.encode("utf-8")) > 512:
            raise AgentRejected("E_HIA_EVALUATION_CLOCK", "original supervisor deadline is unavailable", retry_action="stop")
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate clock field")
                result[key] = value
            return result
        value = json.loads(raw, object_pairs_hook=unique)
        if (type(value) is not dict or set(value) != {"schema", "clock", "deadline_ns", "job_id", "parent_pid"}
                or value["schema"] != "hepta.hia.evaluate-owner-bound.v1"
                or value["clock"] != "linux-clock-monotonic-ns"
                or value["job_id"] != os.environ.get("HEPTA_RUNTIME_JOB_ID")
                or type(value["parent_pid"]) is not int or value["parent_pid"] != os.getppid()):
            raise AgentRejected("E_HIA_EVALUATION_CLOCK", "original supervisor clock binding differs", retry_action="stop")
        return cls(value["deadline_ns"], value["job_id"], value["parent_pid"])

    def bind_context(self, wall_deadline_ns):
        if self.context_wall_ns is not None:
            raise AgentRejected("E_HIA_EVALUATION_CLOCK", "context deadline cannot be rebound", retry_action="stop")
        wall_deadline_ns = _integer(wall_deadline_ns, 1, MAX_NS)
        # Sample monotonic first. Mapping the remaining wall interval from a
        # later monotonic sample would silently add that sampling delay.
        before = _integer(time.monotonic_ns(), 0, MAX_NS)
        wall = _integer(time.time_ns(), 0, MAX_NS)
        remaining = max(0, wall_deadline_ns - wall)
        self.context_wall_ns = wall_deadline_ns
        self.bound_ns = min(self.deadline_ns, before + remaining)
        self.check_final()

    def check_final(self):
        wall_expired = (self.context_wall_ns is not None
                        and time.time_ns() >= self.context_wall_ns)
        # Sample monotonic last: a slow wall-clock read cannot make the final
        # post-flush check accept using an earlier monotonic observation.
        now = _integer(time.monotonic_ns(), 0, MAX_NS)
        if now >= self.bound_ns or wall_expired:
            raise AgentRejected("E_HIA_EVALUATION_DEADLINE",
                "original evaluation window expired; observe the original job",
                "execution", retry_action="observe_original")
        return now

    def child_deadline_ns(self):
        if self.context_wall_ns is None:
            raise AgentRejected("E_HIA_EVALUATION_CLOCK", "context deadline is not bound", retry_action="stop")
        now = self.check_final()
        deadline = self.bound_ns - CLEANUP_NS - FINALIZE_NS
        if now >= deadline:
            raise AgentRejected("E_HIA_EVALUATION_DEADLINE",
                "no time remains before original cleanup and finalization reserves",
                "execution", retry_action="observe_original")
        return deadline


def bounded_call(window, progress, stage, function, *args, **kwargs):
    if window is None:
        return function(*args, **kwargs)
    window.check_final()
    progress.event(stage, 0)
    try:
        result = function(*args, **kwargs)
    except BaseException as primary:
        try:
            progress.event(stage, 2)
        except BaseException as failure:
            secondary(primary, failure)
        raise
    progress.event(stage, 1)
    window.check_final()
    return result


def bounded_batch(window, progress, stage, case_ids, entry_warmup, entry_repetitions,
                  function, *args, **kwargs):
    if window is None:
        return function(*args, **kwargs)
    deadline = window.child_deadline_ns()
    progress.event(stage, 0)
    reservation = progress.reserve_batch(stage, case_ids, entry_warmup, entry_repetitions, deadline)
    # This is a fixed absolute cap, in addition to the original native/context
    # budget owner's remaining timeout. Neither budget is reset by this call.
    kwargs["_deadline_ns"] = deadline
    kwargs["_progress"] = reservation
    try:
        result = function(*args, **kwargs)
    except BaseException as primary:
        try:
            progress.event(stage, 2)
        except BaseException as failure:
            secondary(primary, failure)
        raise
    progress.event(stage, 1)
    window.check_final()
    return result


def bounded_artifact(window, progress, stage, function):
    if window is None:
        return function()
    window.check_final()
    progress.event(stage, 0)
    try:
        result = function()
    except BaseException as primary:
        try:
            progress.event(stage, 2)
        except BaseException as failure:
            secondary(primary, failure)
        raise
    # Record the completed immutable artifact even if the final clock gate is
    # late. This reference is provenance, not a late successful evaluation.
    progress.artifact(stage, result)
    progress.event(stage, 1)
    window.check_final()
    return result


def finish_report(window, progress, payload, stream):
    """The original exit status still gates success after the final flush."""
    if window is not None:
        window.check_final()
        if type(payload) is not bytes or len(payload) > 32 * 1024:
            raise AgentRejected("E_HIA_EVALUATION_PROGRESS_LIMIT",
                "bounded worker report exceeds 32 KiB", retry_action="observe_original")
        progress.event(8, 0)
    written = stream.write(payload)
    if type(written) is not int or written != len(payload):
        raise OSError("incomplete original Worker report write")
    stream.flush()
    if window is not None:
        progress.event(8, 1)
        window.check_final()
