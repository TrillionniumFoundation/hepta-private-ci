"""Bounded create-only evidence; retain the first failure and completed prefix."""
import hashlib
import json
import math
import os
from pathlib import Path
import time

from . import config as C


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if hasattr(value, "tolist"):
        return clean(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    return value


class Evidence:
    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.started = time.monotonic()
        self.state = dict(schema=C.SCHEMA, complete=False, all_passed=False,
                          first_error=None, cleanup_errors=[], current_case=None,
                          counts={}, checks=[], cases=[], files=[],
                          bytes_written=0, requested_write_bytes=0,
                          source_checks={}, environment={}, model_forward=0,
                          model_backward=0, training_entries=0)
        self.trace = os.open(self.output / "TRACE.jsonl",
                             os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.trace_hash = hashlib.sha256()
        self.trace_bytes = 0

    def checkpoint(self):
        if time.monotonic() - self.started > C.SOFT_SECONDS:
            raise TimeoutError("fixed qualification soft deadline")

    def take(self, name, n=1):
        self.checkpoint()
        count = self.state["counts"].get(name, 0)
        if n < 0 or count + n > C.LIMITS[name]:
            self.state["rejected_work"] = dict(name=name, previous=count, requested=n)
            raise RuntimeError("predeclared work cap: " + name)
        self.state["counts"][name] = count + n

    def error(self, error, cleanup=False):
        record = dict(type=type(error).__name__, message=str(error), diagnostics=None)
        if cleanup or self.state["first_error"] is not None:
            self.state["cleanup_errors"].append(record)
        else:
            self.state["first_error"] = record
        try:
            record["diagnostics"] = clean(getattr(error, "diagnostics", None))
        except BaseException as diagnostic_error:
            self.state["cleanup_errors"].append(dict(
                type=type(diagnostic_error).__name__, message=str(diagnostic_error),
                stage="preserve_exception_diagnostics", diagnostics=None))

    def _write(self, fd, raw, final=False):
        self.state["requested_write_bytes"] += len(raw)
        if not final and self.state["bytes_written"] + len(raw) > C.DATA_WRITE_CAP:
            raise RuntimeError("data output byte cap")
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise OSError("short evidence write")
            self.state["bytes_written"] += n
            if self.trace is not None and fd == self.trace:
                self.trace_hash.update(view[:n])
                self.trace_bytes += n
            view = view[n:]

    def event(self, kind, fields, maximum):
        raw = (json.dumps(clean({"k": kind, **fields}), separators=(",", ":"),
                          allow_nan=False) + "\n").encode()
        if len(raw) > maximum:
            raise RuntimeError("trace record cap: " + kind)
        self._write(self.trace, raw)

    def check(self, name, ok, observed):
        self.take("checks")
        row = dict(name=name, passed=bool(ok), observed=clean(observed))
        self.state["checks"].append(row)
        if not ok and "first_failed_check" not in self.state:
            self.state["first_failed_check"] = row

    def case(self, name):
        self.take("cases")
        self.state["current_case"] = dict(name=name, stage="started", observations={})
        return self.state["current_case"]["observations"]

    def write_json(self, name, value, cap=C.CASE_FILE_CAP, final=False):
        if Path(name).name != name or name in ("", ".", ".."):
            raise ValueError("flat output filename required")
        raw = (json.dumps(clean(value), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        if len(raw) > cap:
            raise RuntimeError("JSON output file cap: " + name)
        self.state["pending_output"] = dict(name=name, bytes=len(raw))
        fd = os.open(self.output / name,
                     os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        primary = None
        try:
            self._write(fd, raw, final=final)
            os.fsync(fd)
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                os.close(fd)
            except BaseException as error:
                if primary is None:
                    raise
                self.error(error, cleanup=True)
        row = dict(name=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        self.state["files"].append(row)
        self.state.pop("pending_output", None)
        return row

    def finish_case(self):
        current = self.state["current_case"]
        current["stage"] = "complete"
        row = self.write_json(current["name"] + ".json", current)
        self.state["cases"].append(row)
        self.state["current_case"] = None
        os.fsync(self.trace)

    def finish(self):
        try:
            os.fsync(self.trace)
        except BaseException as error:
            self.error(error)
        try:
            os.close(self.trace)
        except BaseException as error:
            self.error(error)
        self.trace = None
        self.state["files"].append(dict(name="TRACE.jsonl", bytes=self.trace_bytes,
                                        sha256=self.trace_hash.hexdigest()))
        self.state["elapsed_seconds"] = time.monotonic() - self.started
        self.state["write_counter_scope"] = "Before final QUALIFICATION.json; stdout supplies its full pin/size."
        self.state["all_passed"] = (self.state["complete"] and
                                    self.state["first_error"] is None and
                                    not self.state["cleanup_errors"] and
                                    all(x["passed"] for x in self.state["checks"]))
        return self.write_json("QUALIFICATION.json", self.state, C.FINAL_REPORT_CAP, final=True)
