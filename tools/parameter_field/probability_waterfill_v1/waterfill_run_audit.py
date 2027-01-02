"""Private-worker audit hooks; no solver or verifier is imported here."""
from contextvars import ContextVar
from fractions import Fraction
from functools import wraps
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

MAX_CALLS = 20000
MAX_MANAGED_BYTES = 32*1024*1024
MAX_CAPTURE_BYTES = 8*1024*1024
EMERGENCY_BYTES = 64*1024


class AuditFault(RuntimeError):
    pass


def clock_pair():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    return dict(wall_ns=time.perf_counter_ns()-start[0],
                cpu_ns=time.process_time_ns()-start[1])


def fraction_record(value):
    if type(value) is Fraction:
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 4096:
            raise AuditFault("audit_fraction_bit_budget")
        return {"__fraction__": [str(value.numerator), str(value.denominator)]}
    raise TypeError("Unsupported audit result type: "+type(value).__name__)


class Journal:
    def __init__(self, output):
        self.output = Path(output)
        (self.output/"calls").mkdir(exist_ok=False)
        self.events = (self.output/"CALLS.jsonl").open("xb")
        self.emergency = (self.output/"EMERGENCY.jsonl").open("xb")
        self.stack = ContextVar("waterfill_audit_stack", default=())
        self.origin = ContextVar("waterfill_audit_origin", default="test")
        self.test_id = None
        self.next_call = 0
        self.managed_bytes = 0
        self.emergency_bytes = 0
        self.counts = {}
        self.faults = []
        self.hooks = []
        self.active = set()
        self.phases = {key: dict(attempts=0, wall_ns=0, cpu_ns=0)
                       for key in ("serialization", "result_storage", "event_io")}
        self.refusal_types = ()

    def phase(self, name, start):
        record = elapsed(start)
        bucket = self.phases[name]
        bucket["attempts"] += 1
        bucket["wall_ns"] += record["wall_ns"]
        bucket["cpu_ns"] += record["cpu_ns"]
        return record

    def fail(self, stage, error, call_id=None):
        counts_at_fault = {name: {key: dict(value) if key == "origins" else value
                                 for key, value in counts.items()}
                           for name, counts in self.counts.items()}
        item = dict(stage=stage, call_id=call_id, error_type=type(error).__name__,
                    message=str(error), active_call_ids=sorted(self.active),
                    counts_at_fault=counts_at_fault)
        self.faults.append(item)
        try:
            raw = (json.dumps(dict(kind="audit_fault", **item), sort_keys=True,
                              allow_nan=False)+"\n").encode()
            if self.emergency_bytes+len(raw) <= EMERGENCY_BYTES:
                self.emergency.write(raw)
                self.emergency.flush()
                os.fsync(self.emergency.fileno())
                self.emergency_bytes += len(raw)
            os.write(2, raw)
        except BaseException:
            try:
                os.write(2, b'{"kind":"audit_fault","detail_capture_failed":true}\n')
            except BaseException:
                pass
        return AuditFault(stage)

    def write_managed(self, stream, raw):
        if self.managed_bytes+len(raw) > MAX_MANAGED_BYTES:
            raise AuditFault("managed_output_byte_budget")
        written = stream.write(raw)
        self.managed_bytes += written
        stream.flush()
        os.fsync(stream.fileno())
        if written != len(raw):
            raise AuditFault("short_output_write")

    def event(self, kind, **fields):
        start = clock_pair()
        try:
            item = dict(kind=kind, wall_clock_ns=time.time_ns(),
                        monotonic_ns=time.perf_counter_ns(), process_cpu_ns=time.process_time_ns(),
                        test_id=self.test_id, **fields)
            raw = (json.dumps(item, sort_keys=True, allow_nan=False)+"\n").encode()
            self.write_managed(self.events, raw)
        except BaseException as error:
            raise self.fail("event_persistence", error, fields.get("call_id")) from error
        finally:
            self.phase("event_io", start)

    def capture(self, call_id, label, suffix, make_value):
        start = clock_pair()
        path = self.output/"calls"/("%06d-%s.json" % (call_id, suffix))
        try:
            payload = dict(schema="hepta.waterfill-audit-value.v1", call_id=call_id,
                           function=label, value=make_value())
            raw = (json.dumps(payload, default=fraction_record, sort_keys=True,
                              separators=(",", ":"), allow_nan=False)+"\n").encode()
            if len(raw) > MAX_CAPTURE_BYTES:
                raise AuditFault("single_result_capture_byte_budget")
            digest = hashlib.sha256(raw).hexdigest()
        except BaseException as error:
            timing = self.phase("serialization", start)
            self.event("serialization_failed", call_id=call_id, function=label,
                       suffix=suffix, timing=timing, error_type=type(error).__name__,
                       message=str(error))
            raise self.fail("result_serialization", error, call_id) from error
        timing = self.phase("serialization", start)
        self.event("result_serialized", call_id=call_id, function=label, suffix=suffix,
                   bytes=len(raw), sha256=digest, timing=timing)
        start = clock_pair()
        try:
            with path.open("xb") as stream:
                self.write_managed(stream, raw)
        except BaseException as error:
            timing = self.phase("result_storage", start)
            self.event("result_storage_failed", call_id=call_id, function=label,
                       suffix=suffix, path=str(path.relative_to(self.output)), timing=timing,
                       error_type=type(error).__name__, message=str(error))
            raise self.fail("result_storage", error, call_id) from error
        timing = self.phase("result_storage", start)
        self.event("result_persisted", call_id=call_id, function=label, suffix=suffix,
                   path=str(path.relative_to(self.output)), bytes=len(raw),
                   sha256=digest, timing=timing)
        return str(path.relative_to(self.output))


    def install(self, owner, attribute, label):
        original = getattr(owner, attribute)

        @wraps(original)
        def audited(*args, **kwargs):
            counters = self.counts.setdefault(label, dict(attempts=0, original_invocations=0,
                original_returns=0, original_raises=0, wrapper_returns=0,
                nested_attempts=0, blocked_before_original=0, evidence_failures=0, origins={}))
            counters["attempts"] += 1
            origin = self.origin.get()
            counters["origins"][origin] = counters["origins"].get(origin, 0)+1
            parents = self.stack.get()
            counters["nested_attempts"] += bool(parents)
            if self.faults or self.next_call >= MAX_CALLS:
                counters["blocked_before_original"] += 1
                raise self.fail("new_call_blocked", AuditFault("audit_fault_or_call_budget"))
            self.next_call += 1
            call_id = self.next_call
            parent_id = parents[-1] if parents else None
            token = self.stack.set(parents+(call_id,))
            self.active.add(call_id)
            try:
                self.event("call_begin", call_id=call_id, parent_id=parent_id,
                           function=label, origin=origin,
                           prefix_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                counters["original_invocations"] += 1
                start = clock_pair()
                try:
                    value = original(*args, **kwargs)
                except BaseException as error:
                    timing = elapsed(start)
                    counters["original_raises"] += 1
                    self.active.discard(call_id)
                    self.event("original_raised", call_id=call_id, function=label,
                               origin=origin, timing=timing, error_type=type(error).__name__,
                               message=str(error), nested_audit_fault=isinstance(error, AuditFault))
                    self.capture(call_id, label, "exception", lambda: dict(
                        error_type=type(error).__name__, message=str(error),
                        traceback="".join(traceback.format_exception(type(error), error, error.__traceback__))))
                    if isinstance(error, self.refusal_types):
                        refusal_call_id = self.next_call+1
                        origin_token = self.origin.set("audit_refusal_capture")
                        try:
                            error.to_record()
                        finally:
                            self.origin.reset(origin_token)
                        self.event("original_refusal_retained", call_id=call_id,
                                   refusal_call_id=refusal_call_id, error_type=type(error).__name__)
                    raise
                else:
                    timing = elapsed(start)
                    counters["original_returns"] += 1
                    self.active.discard(call_id)
                    self.event("original_returned", call_id=call_id, function=label,
                               origin=origin, timing=timing, return_type=type(value).__name__,
                               prefix_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                    self.capture(call_id, label, "return", lambda: value)
                    counters["wrapper_returns"] += 1
                    return value
            except AuditFault:
                counters["evidence_failures"] += 1
                raise
            finally:
                self.stack.reset(token)

        setattr(owner, attribute, audited)
        self.hooks.append((owner, attribute, original))

    def install_all(self, producer, verifier):
        self.refusal_types = (producer.WaterfillError, verifier.VerificationError)
        for name in ("solve_row", "probability_step", "_solve", "to_record"):
            self.install(producer, name, "producer."+name)
        self.install(producer.WaterfillError, "to_record", "producer.WaterfillError.to_record")
        for name in ("verify_row", "verify_step", "row_check"):
            self.install(verifier, name, "verifier."+name)
        self.install(verifier.VerificationError, "to_record", "verifier.VerificationError.to_record")

    def restore(self):
        for owner, name, original in reversed(self.hooks):
            setattr(owner, name, original)
        self.hooks.clear()

    def snapshot(self):
        return dict(counts=self.counts, phases=self.phases, audit_faults=self.faults,
                    incomplete_call_ids=sorted(self.active), assigned_call_ids=self.next_call,
                    managed_bytes_submitted=self.managed_bytes, emergency_bytes=self.emergency_bytes,
                    nested_intervals_must_not_be_summed=True,
                    producer_and_verifier_share_fraction_infrastructure=True,
                    counts_are_not_utility_or_payment_proof=True)

    def close(self):
        for stream in (self.events, self.emergency):
            try:
                stream.flush()
                os.fsync(stream.fileno())
            finally:
                stream.close()


