"""Lossless function-boundary observer. Never import scientific modules here."""
import base64
import dataclasses
import datetime
from fractions import Fraction
import functools
import hashlib
import json
import os
import time
import traceback
import unittest

MAX_CAPTURE_BYTES = 24 * 1024 * 1024
MAX_SINGLE_CAPTURE_BYTES = 8 * 1024 * 1024
MAX_METADATA_BYTES = 4 * 1024 * 1024
MAX_CALLS, MAX_EVENTS = 10000, 80000


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def json_bytes(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"


def write_new(path, data, sync=False):
    with path.open("xb") as handle:
        if handle.write(data) != len(data):
            raise OSError("short evidence write")
        handle.flush()
        if sync:
            os.fsync(handle.fileno())


def atomic_json(path, value):
    temporary = path.with_name(path.name + ".new")
    write_new(temporary, json_bytes(value), sync=True)
    os.replace(temporary, path)
    descriptor = os.open(str(path.parent), os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class EvidenceFailure(RuntimeError):
    pass


class Observer:
    def __init__(self, root):
        self.root = root
        self.calls, self.events, self.stack = [], [], []
        self.pending_captures, self.capture_index = [], []
        self.capture_bytes = 0
        self.budget_type, self.budgets, self.budget_ids = None, [], {}
        self.failure, self.current_test = None, None
        self.origin_wall = time.perf_counter()
        self.totals = dict(attempts=0, invocations=0, original_returns=0,
                           original_raises=0, delivered_returns=0, delivered_raises=0)

    def poison(self, phase, exc):
        if self.failure is None:
            self.failure = {"phase": phase, "type": type(exc).__name__,
                            "message": str(exc), "utc": utc_now()}

    def event(self, kind, call_id):
        if len(self.events) >= MAX_EVENTS:
            raise EvidenceFailure("event admission limit")
        self.events.append({"sequence": len(self.events), "kind": kind,
                            "call_id": call_id, "test": self.current_test,
                            "wall_since_observer_seconds": time.perf_counter() - self.origin_wall})

    def budget_id(self, value):
        key = id(value)
        if key not in self.budget_ids:
            self.budget_ids[key] = "budget_%04d" % len(self.budgets)
            self.budgets.append(value)
        return self.budget_ids[key]

    def encode(self, value, depth=0):
        if depth > 40:
            raise EvidenceFailure("capture depth admission limit")
        descend = lambda item: self.encode(item, depth + 1)
        if value is None or type(value) in (bool, str):
            return value
        if type(value) is int:
            return {"$": "int", "hex": format(value, "x")}
        if type(value) is float:
            return {"$": "float", "hex": value.hex()}
        if type(value) is Fraction:
            return {"$": "Fraction", "n_hex": format(value.numerator, "x"),
                    "d_hex": format(value.denominator, "x")}
        if type(value) is bytes:
            return {"$": "bytes", "length": len(value),
                    "base64": base64.b64encode(value).decode("ascii")}
        if self.budget_type is not None and type(value) is self.budget_type:
            return {"$": "Budget", "id": self.budget_id(value),
                    "attributes": descend(vars(value))}
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            return {"$": "dataclass", "module": type(value).__module__,
                    "class": type(value).__name__,
                    "fields": {field.name: descend(getattr(value, field.name))
                               for field in dataclasses.fields(value)}}
        if type(value) in (tuple, list):
            return {"$": type(value).__name__, "items": [descend(item) for item in value]}
        if type(value) is dict:
            return {"$": "dict", "items": [[descend(k), descend(v)] for k, v in value.items()]}
        raise EvidenceFailure("unsupported original capture type: " + type(value).__module__ + "." + type(value).__name__)

    def exception(self, exc):
        return {"type": type(exc).__name__, "module": type(exc).__module__,
                "args": exc.args, "attributes": vars(exc),
                "traceback": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))}

    def capture(self, call_id, phase, value):
        data = json_bytes(self.encode(value))
        if len(data) > MAX_SINGLE_CAPTURE_BYTES or self.capture_bytes + len(data) > MAX_CAPTURE_BYTES:
            raise EvidenceFailure("complete capture bytes admission limit")
        relative = "captures/%06d_%s.json" % (call_id, phase)
        path = self.root / relative
        write_new(path, data)
        entry = {"path": relative, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self.capture_bytes += len(data)
        self.capture_index.append(entry)
        self.pending_captures.append(path)
        return entry

    def wrap(self, function, qualified_name):
        @functools.wraps(function)
        def observed(*args, **kwargs):
            self.totals["attempts"] += 1
            if self.failure is not None:
                raise EvidenceFailure("science blocked after evidence failure")
            if len(self.calls) >= MAX_CALLS:
                exc = EvidenceFailure("call admission limit")
                self.poison("before_call", exc)
                raise exc
            call_id = len(self.calls)
            call = {"id": call_id, "name": qualified_name, "test": self.current_test,
                    "parent": self.stack[-1] if self.stack else None,
                    "invoked": False, "original_outcome": None, "delivered": False,
                    "evidence_complete": False}
            self.calls.append(call)
            try:
                self.event("attempt", call_id)
                call["before"] = self.capture(call_id, "before", {"args": args, "kwargs": kwargs})
                self.event("invoked", call_id)
            except BaseException as exc:
                self.poison("before_call", exc)
                raise EvidenceFailure("pre-call evidence failed") from exc
            call["invoked"] = True
            self.totals["invocations"] += 1
            self.stack.append(call_id)
            start_wall, start_cpu = time.perf_counter(), time.process_time()
            try:
                value = function(*args, **kwargs)
            except BaseException as original:
                call["original_outcome"] = "raise"
                self.totals["original_raises"] += 1
                call["inclusive_wall_seconds"] = time.perf_counter() - start_wall
                call["inclusive_cpu_seconds"] = time.process_time() - start_cpu
                self.stack.pop()
                try:
                    self.event("original_raise", call_id)
                    call["after"] = self.capture(call_id, "after", {
                        "args": args, "kwargs": kwargs, "exception": self.exception(original)})
                    self.event("delivered_raise", call_id)
                    call["evidence_complete"] = True
                except BaseException as evidence:
                    self.poison("after_original_raise", evidence)
                call["delivered"] = True
                self.totals["delivered_raises"] += 1
                raise
            else:
                call["original_outcome"] = "return"
                self.totals["original_returns"] += 1
                call["inclusive_wall_seconds"] = time.perf_counter() - start_wall
                call["inclusive_cpu_seconds"] = time.process_time() - start_cpu
                self.stack.pop()
                try:
                    self.event("original_return", call_id)
                    call["after"] = self.capture(call_id, "after", {
                        "args": args, "kwargs": kwargs, "return": value})
                    self.event("delivered_return", call_id)
                except BaseException as evidence:
                    self.poison("after_original_return", evidence)
                    raise EvidenceFailure("original function returned; post-call evidence failed") from evidence
                call["delivered"] = True
                call["evidence_complete"] = True
                self.totals["delivered_returns"] += 1
                return value
        return observed

    def snapshot(self):
        return {"totals": dict(self.totals), "calls": self.calls,
                "events": self.events, "captures": self.capture_index,
                "capture_bytes": self.capture_bytes, "evidence_failure": self.failure,
                "budgets": [self.encode(budget) for budget in self.budgets],
                "boundary_times_are_nested_and_must_not_be_added": True,
                "budget_snapshots_are_cumulative_and_must_not_be_added_across_calls": True}

    def flush(self, checkpoint):
        payload = self.snapshot()
        if len(json_bytes(payload)) > MAX_METADATA_BYTES:
            raise EvidenceFailure("call metadata admission limit")
        for path in self.pending_captures:
            with path.open("rb") as handle:
                os.fsync(handle.fileno())
        self.pending_captures.clear()
        atomic_json(self.root / "CALL_LEDGER.json", payload)
        atomic_json(self.root / "CHECKPOINT.json", checkpoint)


class FrozenResult(unittest.TestResult):
    def __init__(self, observer, run_id):
        super().__init__()
        self.observer, self.run_id, self.records = observer, run_id, []

    def startTest(self, test):
        super().startTest(test)
        self.observer.current_test = test._testMethodName
        self.records.append({"method": test._testMethodName, "status": "started",
                             "start_utc": utc_now(), "start_wall": time.perf_counter(),
                             "start_cpu": time.process_time()})

    def addSuccess(self, test):
        super().addSuccess(test)
        self.records[-1]["status"] = "passed"

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.records[-1].update(status="failed", original_traceback=self.failures[-1][1])

    def addError(self, test, err):
        super().addError(test, err)
        self.records[-1].update(status="error", original_traceback=self.errors[-1][1])

    def stopTest(self, test):
        row = self.records[-1]
        row["inclusive_wall_seconds"] = time.perf_counter() - row.pop("start_wall")
        row["inclusive_cpu_seconds"] = time.process_time() - row.pop("start_cpu")
        row["end_utc"] = utc_now()
        try:
            self.observer.flush({"run_id": self.run_id, "phase": "test_finished",
                                 "tests": self.records, "unknown_uncheckpointed_suffix": True})
        except BaseException as exc:
            self.observer.poison("test_checkpoint", exc)
        if self.observer.failure is not None:
            self.stop()
        self.observer.current_test = None
        super().stopTest(test)
