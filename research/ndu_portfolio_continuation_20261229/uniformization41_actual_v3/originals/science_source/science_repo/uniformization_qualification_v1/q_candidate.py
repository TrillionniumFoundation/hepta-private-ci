"""Exactly the fixed candidate calls; preserve each original before validation."""

from dataclasses import asdict
import importlib
import time
from .q_contract import CALL_NS, CANDIDATE_WIRE_BITS
from .q_checks import candidate_checks
from .q_io import Failure, require, safe_error, wire


def load_candidate():
    return importlib.import_module("finite_ctmc_uniformization_v1")


def _invoke(api, path, case_id, deadline_ns, limit, expected_code, input_pin, writer):
    writer.event({"stage": "candidate", "case_id": case_id, "event": "ENTER",
                  "input_sha256": input_pin["sha256"], "deadline_ns": deadline_ns,
                  "operation_limit": limit})
    original = {"schema": "hepta.uniformization-qualification.candidate-original.v1",
                "case_id": case_id, "input_sha256": input_pin["sha256"],
                "deadline_ns": deadline_ns, "operation_limit": limit,
                "expected_code": expected_code}
    try:
        value = api.semigroup_direction(path, deadline_ns=deadline_ns, operation_limit=limit)
    except BaseException as exc:
        known = type(exc) in (api.UniformizationError, api.UniformizationDeadline)
        matched = (known and exc.code == expected_code
                   and type(exc) is (api.UniformizationDeadline if expected_code == "DEADLINE"
                                     else api.UniformizationError))
        if not matched:
            failure = Failure()
            failure.remember(exc, "candidate_call")
            failure.attempt("candidate_exception_diagnostic", lambda: original.update({
                "outcome": "RAISE", "exception": safe_error(exc)}))
            if known:
                failure.attempt("candidate_work_diagnostic", lambda: original.update({
                    "code": exc.code, "work": wire(asdict(exc.work), CANDIDATE_WIRE_BITS)}))
            failure.attempt("retain_unexpected_candidate_exception",
                            lambda: writer.write("candidate/" + case_id + ".json", original, emergency=True))
            failure.reraise()
        original.update({"outcome": "RAISE", "exception": safe_error(exc),
                         "code": exc.code, "work": wire(asdict(exc.work), CANDIDATE_WIRE_BITS)})
        pin = writer.write("candidate/" + case_id + ".json", original)
        writer.event({"stage": "candidate", "case_id": case_id, "event": "RAISE",
                      "code": exc.code, "result": pin})
        return None, exc, pin
    original.update({"outcome": "RETURN", "result": wire(asdict(value), CANDIDATE_WIRE_BITS)})
    pin = writer.write("candidate/" + case_id + ".json", original)
    writer.event({"stage": "candidate", "case_id": case_id, "event": "RETURN", "result": pin})
    return value, None, pin


def run_candidates(api, positives, rejections, recipes, input_pin, writer, checkpoint):
    values, pins, checks = {}, [], []
    for fixture in positives:
        checkpoint()
        path = api.FiniteGeneratorPath(**fixture.fields())
        deadline = time.monotonic_ns() + CALL_NS
        value, error, pin = _invoke(api, path, fixture.case_id, deadline, 65536,
                                    None, input_pin, writer)
        require(error is None, "POSITIVE_UNEXPECTED_REJECTION")
        check = candidate_checks(value, fixture, api.UniformizedDirection, deadline)
        values[fixture.case_id] = value
        pins.append(pin)
        checks.append({"case_id": fixture.case_id, **check})
    for spec, recipe in zip(rejections, recipes):
        checkpoint()
        path = (api.FiniteGeneratorPath(**recipe["fields"]) if recipe["construct_path"]
                else recipe["raw_payload"])
        deadline = 0 if recipe["deadline_mode"] == "ABSOLUTE_ZERO" else time.monotonic_ns() + CALL_NS
        value, error, pin = _invoke(api, path, spec.case_id, deadline, recipe["operation_limit"],
                                    spec.expected_code, input_pin, writer)
        require(value is None and error is not None, "REJECTION_RETURNED_RESULT:" + spec.case_id)
        work = error.work
        require(type(work.attempts) is int and work.attempts > 0
                and work.attempts == sum(n for _, n in work.by_kind), "REJECTION_WORK")
        require(tuple(sorted(dict(work.by_kind).items())) == work.by_kind
                and all(type(n) is int and n > 0 for _, n in work.by_kind), "REJECTION_WORK_KINDS")
        require(work.completed_terms == 0 and work.operation_limit == recipe["operation_limit"]
                and work.deadline_ns == deadline and work.elapsed_ns >= 0, "REJECTION_CALL_RECEIPT")
        if spec.case_id == "R22_operation_budget":
            require(work.attempts == 2 and work.expired is False, "R22_EXACT")
        elif spec.case_id == "R23_preexpired_deadline":
            require(work.attempts == 1 and work.expired is True, "R23_EXACT")
        else:
            require(work.expired is False and work.attempts <= work.operation_limit, "REJECTION_NOT_TIMEOUT")
        pins.append(pin)
        checks.append({"case_id": spec.case_id, "passed": True, "code": error.code,
                       "attempts": work.attempts, "completed_terms": work.completed_terms,
                       "reference_calls": 0})
    require(len(pins) == 32 and len(values) == 9 and writer.sequence == 64, "CANDIDATE_COUNTS")
    return values, pins, checks
