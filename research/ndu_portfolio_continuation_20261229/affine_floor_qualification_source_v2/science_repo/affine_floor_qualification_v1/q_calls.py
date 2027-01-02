"""One actual entry per case, durable intent and lossless outcome before checks."""
import traceback
from time import monotonic_ns

from affine_observation_floor_v1.bridge import BoundFloorRequest, request_from_quantized_bridge
from affine_observation_floor_v1.contract import FloorResult
from affine_observation_floor_v1.core import joint_observation_floor
from dyadic_endpoint_v1.contract import WorkSnapshot
from .q_contract import CALL_NS, DIRECT_POSITIVE
from .q_io import canonical, identity
from .q_typed import pack

def typename(value):
    return type(value).__module__ + "." + type(value).__qualname__

def one(case, index, originals, failure, clock):
    clock.check()
    deadline = min(clock.deadline, monotonic_ns() + CALL_NS)
    if case.deadline_mode == "expired":
        deadline = 0
    elif case.deadline_mode == "invalid":
        deadline = True
    kwargs = {"deadline_ns": deadline, "operation_limit": case.limit}
    prefix = "cases/" + case.case_id + "/"
    before = {"schema": "floor35.typed-input.v1", "case_id": case.case_id,
              "entry": case.entry, "synthetic_bridge": case.synthetic_bridge,
              "value": pack(case.value, clock), "kwargs": pack(kwargs, clock)}
    originals.write(prefix + "INPUT_BEFORE.json", before)
    enter = {"case_id": case.case_id, "ordinal": index, "entry": case.entry,
             "stage": "call_intent_durable", "input": identity(canonical(before))}
    originals.write(prefix + "ENTERED.json", enter)
    originals.event("CANDIDATE_EVENTS.jsonl", {"event": "enter", **enter})
    clock.check()
    started = monotonic_ns()
    value = error = work = None
    try:
        if case.entry == "floor":
            value = joint_observation_floor(case.value, **kwargs)
        else:
            value = request_from_quantized_bridge(case.value, **kwargs)
    except BaseException as caught:
        error = caught
        actual_code = getattr(error, "code", str(error))
        if typename(error) != case.expected_type or actual_code != case.expected_code:
            failure.remember("candidate:" + case.case_id, error)
    ended = monotonic_ns()
    if error is None:
        wanted = FloorResult if case.entry == "floor" else BoundFloorRequest
        if case.expected_type is not None or type(value) is not wanted:
            failure.remember("candidate-result:" + case.case_id,
                             AssertionError("unexpected return type or expected refusal"))
        work = getattr(value, "work", None)
    else:
        work = getattr(error, "work", None)
    if work is not None and type(work) is not WorkSnapshot:
        failure.remember("candidate-work:" + case.case_id, TypeError("foreign work snapshot"))
    if failure.primary is not None:
        failure.attempt("candidate-failure-cleanup-clock", clock.start_cleanup)
    outcome = None

    def retain_outcome():
        nonlocal outcome
        if error is None:
            outcome = {"schema": "floor35.typed-outcome.v1", "case_id": case.case_id,
                       "kind": "returned", "type": typename(value),
                       "value": pack(value, clock), "exception": None}
        else:
            trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
            if len(trace) > 16384:
                raise ValueError("exception traceback cap")
            outcome = {"schema": "floor35.typed-outcome.v1", "case_id": case.case_id,
                       "kind": "raised", "type": typename(error), "value": None,
                       "exception": {"args": pack(error.args, clock),
                                     "code": getattr(error, "code", None),
                                     "message": str(error), "work": pack(work, clock),
                                     "traceback": trace}}
        originals.write(prefix + "OUTCOME.json", outcome)

    failure.attempt("retain-outcome:" + case.case_id, retain_outcome)
    if failure.primary is not None:
        failure.attempt("retention-failure-cleanup-clock", clock.start_cleanup)

    def retain_after():
        after = dict(before)
        after["value"] = pack(case.value, clock)
        after["kwargs"] = pack(kwargs, clock)
        originals.write(prefix + "INPUT_AFTER.json", after)
        if canonical(after) != canonical(before):
            raise AssertionError("candidate mutated supplied input")

    failure.attempt("retain-input-after:" + case.case_id, retain_after)
    if error is None and type(value) is FloorResult and case.case_id in DIRECT_POSITIVE:
        failure.attempt("retain-source-wire:" + case.case_id,
                        lambda: originals.raw(prefix + "SOURCE.json", value.source_wire))
        failure.attempt("retain-evidence-wire:" + case.case_id,
                        lambda: originals.raw(prefix + "EVIDENCE.json", value.evidence_wire))
    row = {"case_id": case.case_id, "ordinal": index, "entry": case.entry,
           "kind": "raised" if error is not None else "returned",
           "type": typename(error) if error is not None else typename(value),
           "code": getattr(error, "code", str(error)) if error is not None else None,
           "started_ns": started, "ended_ns": ended, "call_wall_ns": ended - started,
           "work_attempts": None if work is None else work.attempts,
           "work_completed": None if work is None else work.completed,
           "retained_without_failure": failure.primary is None,
           "outcome": None if outcome is None else identity(canonical(outcome))}
    failure.attempt("retain-done:" + case.case_id,
                    lambda: originals.write(prefix + "DONE.json", row))
    failure.attempt("candidate-done-event:" + case.case_id,
                    lambda: originals.event("CANDIDATE_EVENTS.jsonl", {"event": "done", **row}))
    failure.raise_first()
    clock.check()
    return row
