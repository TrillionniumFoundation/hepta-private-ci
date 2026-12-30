"""Attempted work, immutable limits, and a persistent cooperative deadline."""
import math
import time
from finite_census_interval_v2 import interval_fixed as f, elementary as e

LIMITS = {
    "endpoint_validations": 765, "node_validations": 127,
    "action_validations": 64, "child_validations": 512,
    "parent_checks": 126, "traversal_nodes": 127, "traversal_edges": 512,
    "policy_entries": 127, "binding_nodes": 127, "binding_actions": 64,
    "target_bindings": 64, "moment_boxes": 64, "feasibility_checks": 64,
    "risk_values": 128, "square_root_entries": 128, "inverse_entries": 64,
    "residual_edges": 1024, "residual_nodes": 127,
    "completed_actions": 64, "completed_nodes": 127,
    "finite_support_actions": 64, "finite_support_points": 512,
    "finite_support_segments": 448, "finite_extrema_segments": 448,
    "value_intersections": 127,
    "regret_nodes": 127, "selected_regret_edges": 512,
}
TOTAL_LIMIT = 8192
MAX_SECONDS = 120.0
ARITHMETIC_LIMITS = {
    "fixed": {"integer_square_root_calls": 98944},
    "elementary": {"h_evaluations": 16448, "cosh_series_terms": 1315840,
        "log_series_terms": 2105344, "inverse_calls": 64,
        "inverse_point_calls": 128, "inverse_iterations": 16384},
}


class MomentDeadline(TimeoutError):
    pass


class WorkLimitExceeded(RuntimeError):
    pass


class Deadline:
    def __init__(self, earlier=None):
        now = time.monotonic()
        if earlier is not None and (type(earlier) not in (int, float)
                                    or not math.isfinite(earlier)):
            raise ValueError("finite earlier monotonic deadline required")
        self.expires_at = now + MAX_SECONDS if earlier is None else min(now + MAX_SECONDS, earlier)
        self.expired = False

    def expire(self):
        self.expired = True

    def check(self):
        if self.expired or time.monotonic() >= self.expires_at:
            self.expired = True
            raise MomentDeadline("persistent moment-core deadline reached")


def arithmetic_snapshot():
    return {"fixed": dict(f.WORK), "elementary": dict(e.WORK)}


def arithmetic_delta(before):
    after = arithmetic_snapshot()
    result = {}
    for group, limits in ARITHMETIC_LIMITS.items():
        if set(before[group]) != set(limits) or set(after[group]) != set(limits):
            raise ValueError("original arithmetic counter schema changed")
        result[group] = {}
        for key in limits:
            old, new = before[group][key], after[group][key]
            if type(old) is not int or type(new) is not int or not 0 <= old <= new:
                raise ValueError("counter reset or concurrency is unsupported")
            result[group][key] = new - old
    return result


class Attempt:
    """Supply this object explicitly so a caller can preserve it after any exception."""
    def __init__(self, deadline):
        if type(deadline) is not Deadline:
            raise TypeError("one shared nominal Deadline required")
        self.deadline = deadline
        self.status, self.phase, self.kind = "CREATED", "created", None
        self.counts = {name: 0 for name in LIMITS}
        self.total = 0
        self.before = self.arithmetic_work = None
        self.original_error = self.retention_error = None
        self.started = self.elapsed_host_seconds = None

    def begin(self, kind):
        if self.status != "CREATED":
            raise ValueError("one fresh Attempt per public call")
        self.kind, self.status, self.phase = kind, "RUNNING", "input_validation"
        self.started = time.monotonic()
        self.before = arithmetic_snapshot()
        self.deadline.check()

    def tick(self, name):
        if self.status != "RUNNING" or name not in self.counts:
            raise ValueError("active known work category required")
        self.counts[name] += 1
        self.total += 1
        self.deadline.check()
        if self.counts[name] > LIMITS[name] or self.total > TOTAL_LIMIT:
            raise WorkLimitExceeded("fixed attempted work cap: " + name)

    def checkpoint(self, phase=None):
        if phase is not None:
            self.phase = phase
        self.deadline.check()

    def retain_arithmetic(self):
        try:
            self.arithmetic_work = arithmetic_delta(self.before)
        except TimeoutError:
            raise
        except Exception as error:
            self.arithmetic_work = None
            self.retention_error = {"type": type(error).__name__, "message": str(error)[:1024]}

    def finish(self):
        self.checkpoint("final_work_gate")
        self.arithmetic_work = arithmetic_delta(self.before)
        for group, limits in ARITHMETIC_LIMITS.items():
            if any(self.arithmetic_work[group][key] > cap for key, cap in limits.items()):
                raise WorkLimitExceeded("original P256 arithmetic work cap")
        if self.arithmetic_work["elementary"]["inverse_calls"] != self.counts["inverse_entries"]:
            raise ValueError("original inverse entries disagree with attempted ledger")
        self.checkpoint()
        self.elapsed_host_seconds = time.monotonic() - self.started
        self.status, self.phase = "COMPLETE", "complete"

    def failed(self, error, status):
        self.status = status
        self.original_error = {"type": type(error).__name__, "message": str(error)[:2048]}
        self.elapsed_host_seconds = None if self.started is None else time.monotonic() - self.started
        if isinstance(error, TimeoutError):
            self.deadline.expire()
        self.retain_arithmetic()

    def record(self):
        return {"status": self.status, "phase": self.phase, "kind": self.kind,
            "attempted_units": self.total, "categories": dict(self.counts),
            "limits": dict(LIMITS), "total_limit": TOTAL_LIMIT,
            "failure_tick_includes_rejected_attempt": True,
            "arithmetic_work": self.arithmetic_work, "arithmetic_retention_error": self.retention_error,
            "original_error": self.original_error, "deadline_expired": self.deadline.expired,
            "elapsed_host_seconds": self.elapsed_host_seconds, "actual_host_fee": None,
            "host_time_scope": "begin_validation_to_final_gate_excludes_import_input_creation_and_external_recording",
            "whole_cpu_or_native_W_measure": False, "authority": "DENY_ALL"}


class MomentFailure(RuntimeError):
    def __init__(self, record):
        self.detail = record
        self.root = self.policy = self.gap = None
        self.authority = "DENY_ALL"
        super().__init__(record["status"] + ": " + record["phase"])

    def record(self):
        return {"attempt": self.detail, "root": None, "policy": None, "gap": None,
            "natural_population_coverage": None, "actual_host_fee": None, "authority": "DENY_ALL"}


def invoke(kind, attempt, body):
    if type(attempt) is not Attempt or attempt.status != "CREATED":
        raise ValueError("one unused nominal Attempt required")
    try:
        attempt.begin(kind)
        result = body(attempt)
        attempt.finish()
        return result, attempt.record()
    except TimeoutError as error:
        attempt.failed(error, "TIMED_OUT")
        raise
    except Exception as error:
        from .types import UnknownInput, EmptyMomentSet
        status = ("UNKNOWN_INPUT" if isinstance(error, UnknownInput) else
                  "EMPTY_MOMENT_SET" if isinstance(error, EmptyMomentSet) else
                  "WORK_LIMIT" if isinstance(error, WorkLimitExceeded) else
                  "INPUT_REJECTED" if attempt.phase == "input_validation" else "NOT_ENCLOSED")
        attempt.failed(error, status)
        raise MomentFailure(attempt.record()) from error
