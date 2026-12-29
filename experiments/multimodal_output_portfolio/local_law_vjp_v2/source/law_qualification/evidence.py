"""Bounded evidence and first-error preservation for this single entry."""
from pathlib import Path
import hashlib
import json
import math
import os
import time
import traceback
from .config import EXPECTED, UPPER, SCIENTIFIC_SECONDS, TRACE_BYTES, RESULT_BYTES


def clean(value):
    if value is None or type(value) in (bool, int, str):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else {"nonfinite_float": repr(value)}
    if isinstance(value, (list, tuple)):
        return [clean(x) for x in value]
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise TypeError("evidence keys must be strings")
        return {k: clean(v) for k, v in value.items()}
    raise TypeError("unsupported evidence value: "+type(value).__name__)


def encoded(value):
    return (json.dumps(clean(value), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False)+"\n").encode("utf-8")


def _pairs(actual, expected, path=""):
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            raise ValueError("comparison mapping shape: "+path)
        return [pair for key in sorted(expected)
                for pair in _pairs(actual[key], expected[key], path+"/"+key)]
    if isinstance(expected, (tuple, list)):
        if not isinstance(actual, (tuple, list)) or len(actual) != len(expected):
            raise ValueError("comparison sequence shape: "+path)
        return [pair for i, (a, b) in enumerate(zip(actual, expected))
                for pair in _pairs(a, b, path+"/"+str(i))]
    return [(path, float(actual), float(expected))]


class Evidence:
    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=False)
        self.trace = (self.output/"TRACE.jsonl").open("xb", buffering=0)
        self.started = time.monotonic()
        self.counts = {name: 0 for name in (*EXPECTED, *UPPER)}
        self.checks = []
        self.names = set()
        self.first_error = None
        self.primary_exception = None
        self.cleanup_errors = []
        self.active_reference = None
        self.active_candidate = None
        self.trace_bytes = 0

    def deadline(self):
        if time.monotonic()-self.started > SCIENTIFIC_SECONDS:
            raise TimeoutError("fixed cooperative scientific deadline exceeded")

    def bump(self, key, amount=1):
        self.deadline()
        if key not in self.counts or type(amount) is not int or amount < 0:
            raise ValueError("undeclared counter")
        self.counts[key] += amount
        cap = EXPECTED.get(key, UPPER.get(key))
        if self.counts[key] > cap:
            raise ArithmeticError("counter exceeded fixed cap: "+key)

    def record(self, event, payload):
        blob = encoded({"event": event, "payload": payload})
        if self.trace_bytes+len(blob) > TRACE_BYTES:
            raise OSError("fixed trace byte cap exceeded")
        offset = 0
        while offset < len(blob):
            written = self.trace.write(blob[offset:])
            if not written:
                raise OSError("trace short write")
            offset += written
            self.trace_bytes += written

    def error(self, error, where):
        if error is self.primary_exception and self.first_error is not None:
            self.first_error.setdefault("propagated_at", []).append(where)
            return
        row = {"type": type(error).__name__, "message": str(error),
               "where": where, "diagnostics": None}
        if self.first_error is None:
            self.first_error = row
            self.primary_exception = error
        else:
            self.cleanup_errors.append(row)
        try:
            row["traceback"] = traceback.format_exception(type(error), error, error.__traceback__)
            row["diagnostics"] = clean({
                "exception": getattr(error, "diagnostics", None),
                "active_reference": self.active_reference,
                "active_candidate": self.active_candidate})
        except BaseException as cleanup:
            self.cleanup_errors.append({"type": type(cleanup).__name__,
                                        "message": str(cleanup),
                                        "where": where+":clean_diagnostics",
                                        "diagnostics": None})

    def truth(self, name, passed, details):
        if name in self.names:
            raise ValueError("duplicate check name: "+name)
        self.names.add(name)
        row = {"name": name, "passed": bool(passed), "details": details}
        self.checks.append(row)
        self.record("check", row)

    def compare(self, name, actual, expected, absolute, relative):
        coordinates = []
        for path, a, b in _pairs(actual, expected):
            limit = absolute+relative*abs(b)
            difference = a-b
            ok = all(math.isfinite(x) for x in (a, b, difference, limit)) and abs(difference) <= limit
            coordinates.append({"coordinate": path, "actual": a, "expected": b,
                                "difference": difference, "limit": limit, "passed": ok})
        self.truth(name, bool(coordinates) and all(x["passed"] for x in coordinates),
                   {"absolute": absolute, "relative": relative, "coordinates": coordinates})

    def invoke(self, kind, function, payload, rejection=None):
        self.bump(kind+"_attempts")
        active = {"kind": kind, "input": payload, "returned": None}
        self.active_candidate = active
        self.record("candidate_begin", active)
        try:
            result = function()
        except Exception as error:
            if rejection is not None:
                name, type_name, prefix = rejection
                self.bump(kind+"_expected_rejections")
                observed = {"type": type(error).__name__, "message": str(error),
                            "diagnostics": getattr(error, "diagnostics", None)}
                self.truth(name, type(error).__name__ == type_name and str(error).startswith(prefix),
                           {"expected_type": type_name, "expected_prefix": prefix,
                            "observed": observed, "input": payload})
                self.active_candidate = None
                return None
            self.error(error, "candidate:"+kind)
            raise
        active["returned"] = result
        self.bump(kind+"_returns")
        self.record("candidate_return", active)
        self.active_candidate = None
        if rejection is not None:
            self.truth(rejection[0], False, {"expected_rejection": rejection[1:],
                                             "unexpected_return": result})
        return result

    def finish(self, complete, source_before, source_after, expected_names):
        for where, action in (("trace_fsync", lambda: os.fsync(self.trace.fileno())),
                              ("trace_close", self.trace.close)):
            try:
                action()
            except BaseException as error:
                self.error(error, where)
        result = {
            "schema": "ndu.local-law-qualification.result.v1",
            "complete": complete and self.first_error is None,
            "all_passed": complete and self.first_error is None
                          and self.names == set(expected_names)
                          and all(x["passed"] for x in self.checks),
            "checks": self.checks, "counts": self.counts,
            "first_error": self.first_error, "cleanup_errors": self.cleanup_errors,
            "source_before": source_before, "source_after": source_after,
            "elapsed_seconds": time.monotonic()-self.started,
            "trace_bytes": self.trace_bytes,
            "counts_include_result_own_write": False,
            "scope": {"model": 0, "torch": 0, "control_solver": 0, "training_updates": 0,
                      "old_scientific_entries_replayed": 0,
                      "solver_binding": None},
        }
        blob = encoded(result)
        if len(blob) > RESULT_BYTES:
            raise OSError("fixed result byte cap exceeded")
        target = self.output/"RESULT.json"
        with target.open("xb") as handle:
            handle.write(blob)
            handle.flush()
            os.fsync(handle.fileno())
        trace_data = (self.output/"TRACE.jsonl").read_bytes()
        receipt = {"result_bytes": len(blob), "result_sha256": hashlib.sha256(blob).hexdigest(),
                   "trace_bytes": len(trace_data), "trace_sha256": hashlib.sha256(trace_data).hexdigest(),
                   "complete": result["complete"], "all_passed": result["all_passed"],
                   "final_counts": dict(self.counts),
                   "result_own_write_complete": True}
        return result, receipt
