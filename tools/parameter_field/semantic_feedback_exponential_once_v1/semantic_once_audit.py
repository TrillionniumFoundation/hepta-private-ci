"""Bounded buffered observations for one frozen semantic-field functionality run."""
import base64
import dataclasses
from fractions import Fraction
from functools import wraps
import hashlib
import json
import os
from pathlib import Path
import struct
import time
import traceback

MAX_CALLS = 4096
MAX_CAPTURE_BYTES = 2*1024*1024
MAX_MANAGED_BYTES = 64*1024*1024
MAX_EVENT_BYTES = 8*1024*1024


class AuditFault(RuntimeError):
    pass


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    return {"wall_ns": time.perf_counter_ns()-start[0],
            "cpu_ns": time.process_time_ns()-start[1]}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False)+"\n").encode("ascii")


def write_new(path, raw, sync=True):
    path = Path(path)
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short evidence write")
        stream.flush()
        if sync:
            os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def encode(value, depth=0, nodes=None):
    if nodes is None:
        nodes = [0]
    nodes[0] += 1
    if depth > 32 or nodes[0] > 262144:
        raise AuditFault("capture_structure_budget")
    again = lambda item: encode(item, depth+1, nodes)
    if value is None or type(value) is bool:
        return value
    if type(value) is str:
        if len(value.encode("utf-8")) > MAX_CAPTURE_BYTES:
            raise AuditFault("capture_string_budget")
        return value
    if type(value) is int:
        if abs(value).bit_length() > 8192:
            raise AuditFault("capture_integer_budget")
        return {"$int": str(value)}
    if type(value) is float:
        return {"$float64_base64": base64.b64encode(struct.pack(">d", value)).decode(),
                "hex": value.hex()}
    if type(value) is bytes:
        if len(value) > MAX_CAPTURE_BYTES:
            raise AuditFault("capture_bytes_budget")
        return {"$bytes_base64": base64.b64encode(value).decode(),
                "bytes": len(value), "sha256": digest(value)}
    if type(value) is Fraction:
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 8192:
            raise AuditFault("capture_fraction_budget")
        return {"$fraction": [str(value.numerator), str(value.denominator)]}
    if type(value) in (tuple, list):
        return {"$tuple" if type(value) is tuple else "$list": [again(x) for x in value]}
    if type(value) is dict:
        if not all(type(key) is str for key in value):
            raise AuditFault("capture_dictionary_keys")
        return {"$dict": [[key, again(item)] for key, item in value.items()]}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {"$dataclass": type(value).__module__+"."+type(value).__qualname__,
                "fields": [[item.name, again(getattr(value, item.name))]
                           for item in dataclasses.fields(value)]}
    if (type(value).__module__.startswith("_pft_semantic_once_")
            and type(value).__name__ == "StorageBudget"):
        return {"$object": type(value).__module__+"."+type(value).__name__,
                "attributes": again(vars(value))}
    raise AuditFault("unsupported_capture_type:"+type(value).__module__+"."+type(value).__name__)


def explicit_budget(label, args, kwargs):
    if "budget" in kwargs:
        return kwargs["budget"], "keyword"
    if label == "reference.exp_negative_bounds" and len(args) > 1:
        return args[1], "positional_1"
    return None, "not_explicit"


def exception_value(error):
    return {"type": type(error).__name__, "module": type(error).__module__,
            "message": str(error), "args": error.args, "attributes": vars(error),
            "traceback": "".join(traceback.format_exception(
                type(error), error, error.__traceback__))}


class Journal:
    def __init__(self, output):
        self.output = Path(output)
        (self.output/"candidate_bytes").mkdir(exist_ok=False)
        self.captures, self.events, self.calls = [], [], []
        self.streams = {"captures": (self.output/"CAPTURES.jsonl").open("xb"),
                        "events": (self.output/"EVENTS.jsonl").open("xb")}
        self.persisted = {"captures": 0, "events": 0}
        self.capture_bytes = self.event_bytes = 0
        self.stack, self.active, self.hooks, self.faults = [], {}, [], []
        self.counts, self.edges, self.test_id = {}, {}, None
        self.disk_files, self.disk_events = [], []
        self.disk_counts = {"write_attempts": 0, "writes_completed": 0,
                            "read_attempts": 0, "reads_completed": 0,
                            "equal_readbacks": 0, "reader_inputs_replaced": 0,
                            "reader_inputs_not_mapped": 0}
        self.phases = {name: {"wall_ns": 0, "cpu_ns": 0, "attempts": 0}
                       for name in ("serialization", "candidate_io", "flush_io")}

    def phase(self, name, started):
        duration = elapsed(started)
        slot = self.phases[name]
        slot["attempts"] += 1
        slot["wall_ns"] += duration["wall_ns"]
        slot["cpu_ns"] += duration["cpu_ns"]
        return duration

    def fault(self, stage, error, call_id=None):
        self.faults.append({"stage": stage, "call_id": call_id,
                            "type": type(error).__name__, "message": str(error)})

    def event(self, kind, **data):
        started = clock()
        try:
            raw = json_bytes({"event_id": len(self.events)+1, "kind": kind,
                              "test_id": self.test_id, "monotonic_ns": time.perf_counter_ns(),
                              "process_cpu_ns": time.process_time_ns(), **data})
            if self.event_bytes+len(raw) > MAX_EVENT_BYTES:
                raise AuditFault("event_buffer_budget")
            self.events.append(raw)
            self.event_bytes += len(raw)
        finally:
            self.phase("serialization", started)

    def capture(self, call_id, slot, value):
        started = clock()
        try:
            index = len(self.captures)+1
            raw = json_bytes({"capture_id": index, "call_id": call_id,
                              "slot": slot, "value": encode(value)})
            if len(raw) > MAX_CAPTURE_BYTES or self.capture_bytes+len(raw) > MAX_MANAGED_BYTES:
                raise AuditFault("capture_buffer_budget")
            self.captures.append(raw)
            self.capture_bytes += len(raw)
            return {"index": index, "bytes": len(raw), "sha256": digest(raw)}
        finally:
            self.phase("serialization", started)

    def _counts(self, label):
        return self.counts.setdefault(label, {key: 0 for key in (
            "attempts", "original_invocations", "original_returns", "original_raises",
            "wrapper_returns", "wrapper_raises_original", "blocked_before_original",
            "evidence_failures", "inclusive_original_wall_ns", "inclusive_original_cpu_ns")})

    def _writer_returned(self, call, value):
        if type(value) is not dict or type(value.get("data")) is not bytes:
            raise AuditFault("writer_return_contract")
        raw = value["data"]
        if not 0 < len(raw) <= 65536:
            raise AuditFault("writer_byte_contract")
        relative = "candidate_bytes/writer_%06d.json" % call["call_id"]
        started = clock()
        self.disk_counts["write_attempts"] += 1
        try:
            written = write_new(self.output/relative, raw)
            self.disk_counts["writes_completed"] += 1
            item = {"writer_call_id": call["call_id"], "relative_path": relative,
                    "bytes": len(raw), "sha256": digest(raw), "expected_bytes": raw}
            self.disk_files.append(item)
            record = {key: val for key, val in item.items() if key != "expected_bytes"}
            self.disk_events.append({"kind": "writer_bytes_persisted", **record})
            call["disk_write"] = record
            self.event("writer_bytes_persisted", call_id=call["call_id"], **record)
        finally:
            self.phase("candidate_io", started)

    def _reader_arguments(self, call, args, kwargs):
        raw = args[0] if args else kwargs.get("raw")
        match = None
        if not (args and "raw" in kwargs) and type(raw) is bytes:
            match = next((x for x in reversed(self.disk_files)
                          if x["expected_bytes"] == raw), None)
        if match is None:
            self.disk_counts["reader_inputs_not_mapped"] += 1
            call["disk_readback"] = {"mapped": False, "original_arguments_preserved": True}
            return args, kwargs
        started = clock()
        self.disk_counts["read_attempts"] += 1
        try:
            with (self.output/match["relative_path"]).open("rb") as stream:
                actual = stream.read(65537)
            self.disk_counts["reads_completed"] += 1
            call["disk_bytes_readback"] = self.capture(call["call_id"], "disk_bytes_readback", actual)
            equal = actual == raw == match["expected_bytes"]
            record = {"reader_call_id": call["call_id"],
                      "writer_call_id": match["writer_call_id"],
                      "relative_path": match["relative_path"],
                      "bytes_read": len(actual), "sha256_read": digest(actual),
                      "exact_bytes_equal": equal}
            self.disk_events.append({"kind": "reader_disk_readback", **record})
            call["disk_readback"] = {"mapped": True, **record}
            if not equal:
                raise AuditFault("persisted_writer_bytes_differ")
            self.disk_counts["equal_readbacks"] += 1
            self.disk_counts["reader_inputs_replaced"] += 1
            self.event("reader_disk_readback", call_id=call["call_id"], **record)
            if args:
                return (actual,)+args[1:], kwargs
            changed = dict(kwargs)
            changed["raw"] = actual
            return args, changed
        finally:
            self.phase("candidate_io", started)

    def wrap(self, original, label):
        @wraps(original)
        def observed(*args, **kwargs):
            count = self._counts(label)
            count["attempts"] += 1
            call_id = len(self.calls)+1
            parent = self.stack[-1] if self.stack else None
            call = {"call_id": call_id, "parent_id": parent, "function": label,
                    "test_id": self.test_id, "invoked": False,
                    "original_terminal": None, "wrapper_terminal": None}
            self.calls.append(call)
            self.active[call_id] = label
            self.stack.append(call_id)
            if parent is not None:
                edge = self.calls[parent-1]["function"]+" -> "+label
                self.edges[edge] = self.edges.get(edge, 0)+1
            propagating_original = False
            try:
                if self.faults or call_id > MAX_CALLS:
                    raise AuditFault("prior_fault_or_call_budget")
                self.event("call_begin", call_id=call_id, parent_id=parent, function=label)
                call["arguments"] = self.capture(call_id, "arguments",
                                                {"args": args, "kwargs": kwargs})
                budget, role = explicit_budget(label, args, kwargs)
                call["budget_before"], call["budget_argument_role"] = encode(budget), role
                effective_args, effective_kwargs = args, kwargs
                if label == "storage.read_field_bytes":
                    effective_args, effective_kwargs = self._reader_arguments(call, args, kwargs)
                    call["effective_arguments"] = self.capture(call_id, "effective_arguments",
                        {"args": effective_args, "kwargs": effective_kwargs})
                count["original_invocations"] += 1
                call["invoked"] = True
                started = clock()
                try:
                    value = original(*effective_args, **effective_kwargs)
                except BaseException as error:
                    duration = elapsed(started)
                    count["original_raises"] += 1
                    call["original_terminal"] = "raise"
                    call["original_duration"] = duration
                    count["inclusive_original_wall_ns"] += duration["wall_ns"]
                    count["inclusive_original_cpu_ns"] += duration["cpu_ns"]
                    call["exception"] = self.capture(call_id, "exception", exception_value(error))
                    after_budget, _role = explicit_budget(label, effective_args, effective_kwargs)
                    call["budget_after"] = encode(after_budget)
                    call["arguments_after"] = self.capture(call_id, "arguments_after",
                        {"args": effective_args, "kwargs": effective_kwargs})
                    self.event("original_raised", call_id=call_id, function=label,
                               type=type(error).__name__)
                    count["wrapper_raises_original"] += 1
                    call["wrapper_terminal"] = "original_raise"
                    propagating_original = True
                    raise
                else:
                    duration = elapsed(started)
                    count["original_returns"] += 1
                    call["original_terminal"] = "return"
                    call["original_duration"] = duration
                    count["inclusive_original_wall_ns"] += duration["wall_ns"]
                    count["inclusive_original_cpu_ns"] += duration["cpu_ns"]
                    # Completion is counted before result encoding or the disk hook.
                    call["return"] = self.capture(call_id, "return", value)
                    after_budget, _role = explicit_budget(label, effective_args, effective_kwargs)
                    call["budget_after"] = encode(after_budget)
                    call["arguments_after"] = self.capture(call_id, "arguments_after",
                        {"args": effective_args, "kwargs": effective_kwargs})
                    self.event("original_returned", call_id=call_id, function=label)
                    if label == "storage.write_field_bytes":
                        self._writer_returned(call, value)
                    count["wrapper_returns"] += 1
                    call["wrapper_terminal"] = "return"
                    return value
            except BaseException as error:
                if propagating_original:
                    raise
                if not call["invoked"]:
                    count["blocked_before_original"] += 1
                count["evidence_failures"] += 1
                call["wrapper_terminal"] = "evidence_failure"
                self.fault("observer_or_disk_hook", error, call_id)
                if isinstance(error, AuditFault):
                    raise
                raise AuditFault("observer_or_disk_hook") from error
            finally:
                self.active.pop(call_id, None)
                self.stack.pop()
        return observed

    def install(self, module, name, label):
        original = getattr(module, name)
        setattr(module, name, self.wrap(original, label))
        self.hooks.append((module, name, original))

    def restore(self):
        for module, name, original in reversed(self.hooks):
            setattr(module, name, original)
        self.hooks.clear()

    def snapshot(self):
        balance = {}
        for label, item in self.counts.items():
            balance[label] = {
                "attempts_balanced": item["attempts"] ==
                    item["original_invocations"]+item["blocked_before_original"],
                "originals_completed": item["original_invocations"] ==
                    item["original_returns"]+item["original_raises"],
                "wrapper_returns_preserved": item["wrapper_returns"] == item["original_returns"],
                "wrapper_raises_preserved": item["wrapper_raises_original"] == item["original_raises"]}
        return {"counts": self.counts, "call_edges": self.edges, "balance": balance,
                "active_calls": dict(self.active), "faults": self.faults,
                "call_records": len(self.calls), "capture_records": len(self.captures),
                "event_records": len(self.events), "capture_bytes": self.capture_bytes,
                "event_bytes": self.event_bytes, "persisted_records": dict(self.persisted),
                "disk_counts": self.disk_counts, "disk_events": self.disk_events,
                "phases": self.phases, "nested_timings_must_not_be_added": True,
                "origin_authentication": False,
                "hard_interruption_uncheckpointed_suffix": "unknown"}

    def checkpoint(self, name):
        if name not in ("READY", "MIDPOINT", "FINAL"):
            raise AuditFault("checkpoint_name")
        started = clock()
        try:
            for key, values in (("captures", self.captures), ("events", self.events)):
                raw = b"".join(values[self.persisted[key]:])
                stream = self.streams[key]
                if stream.write(raw) != len(raw):
                    raise OSError("short checkpoint append")
                stream.flush()
                os.fsync(stream.fileno())
                self.persisted[key] = len(values)
            write_new(self.output/("CHECKPOINT_"+name+".json"), json_bytes(self.snapshot()))
        finally:
            self.phase("flush_io", started)

    def close(self):
        try:
            self.checkpoint("FINAL")
            write_new(self.output/"CALLS.json", json_bytes({"calls": self.calls}))
            write_new(self.output/"AUDIT_SUMMARY.json", json_bytes(self.snapshot()))
        finally:
            for stream in self.streams.values():
                stream.close()
