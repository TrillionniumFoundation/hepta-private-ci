"""Exactly one quantizer per case; only postseal original validate calls."""
import hashlib
import time
from .q_contract import CALL_NS, CANDIDATE_WORK_LIMIT, BACKEND_WORK_LIMIT
from .q_io import Failure, require, safe_error, wire
from .q_snapshot import snapshot, report_fields


def work_json(report):
    return wire(report_fields(report), 524352)


def retain_result(case_id, value, writer, failure, unexpected=False, pins=None):
    prefix = "candidate/" + case_id
    result_name = "candidate/UNEXPECTED_RETURN.bin" if unexpected else prefix + ".result.bin"
    pins = {} if pins is None else pins

    def save_result():
        pins["result"] = writer.raw(result_name, snapshot(value), emergency=failure.error is not None)
    failure.attempt("complete_return_snapshot", save_result)
    for field in ("source", "evidence"):
        def save_wire():
            chunks = getattr(value, field + "_wire")
            require(type(chunks) is tuple and all(type(x) is bytes for x in chunks), "WIRE_CHUNKS")
            require(sum(len(x) for x in chunks) < 524288, "FIXED_CASE_WIRE_CAP")
            data = b"".join(chunks)
            advertised = getattr(value, field + "_identity")
            require(advertised.bytes == len(data) and advertised.sha256 == hashlib.sha256(data).hexdigest(),
                    "WIRE_ADVERTISED_IDENTITY")
            name = ("candidate/UNEXPECTED_" + field.upper() + ".wire"
                    if unexpected else prefix + "." + field + ".wire")
            pins[field] = writer.raw(name, data, emergency=failure.error is not None)
            pins[field]["chunk_lengths"] = [len(x) for x in chunks]
        failure.attempt("complete_return_" + field + "_wire", save_wire)
    return pins


def call_one(case, writer, checkpoint):
    from dyadic_endpoint_v1.quantizer import quantize_endpoints
    from dyadic_endpoint_v1.bounded import BridgeDeadline, BridgeError
    checkpoint()
    expected = case["expected_error"]
    keywords = {"deadline_ns": time.monotonic_ns() + CALL_NS,
                "operation_limit": CANDIDATE_WORK_LIMIT}
    keywords.update(case["keywords"])
    failure, value, record, state = Failure(), None, {}, {"matched": False}
    start = time.monotonic_ns()
    try:
        value = quantize_endpoints(case["request"], **keywords)
    except BaseException as exc:
        failure.remember(exc, "candidate")
    if failure.error is not None:
        caught = failure.error
        def save_error():
            expected_type = BridgeDeadline if expected == "DEADLINE" else BridgeError
            state["matched"] = (expected is not None and type(caught) is expected_type
                                and caught.code == expected)
            record.update({"case_id": case["case_id"],
                           "status": "EXPECTED_REFUSAL" if state["matched"] else "UNEXPECTED_EXCEPTION",
                           "elapsed_ns": time.monotonic_ns() - start,
                           "call_keywords": keywords, "error": safe_error(caught)})
            record["error"]["code"] = getattr(caught, "code", None)
            if hasattr(caught, "work"):
                record["work"] = work_json(caught.work)
            writer.write("candidate/" + case["case_id"] + ".json", record,
                         emergency=not state["matched"])
        failure.attempt("candidate_exception_classification_and_retention", save_error)
        if state["matched"] and not failure.secondary:
            failure.error = failure.traceback = None
        failure.reraise()
        checkpoint()
        return None, record
    pins = {}
    failure.attempt("post_candidate_phase_gate", checkpoint)
    failure.attempt("completed_candidate_return_retention", lambda: retain_result(
        case["case_id"], value, writer, failure, unexpected=expected is not None, pins=pins))
    if failure.error is not None:
        failure.attempt("completed_candidate_failure_record", lambda: writer.write(
            "candidate/" + case["case_id"] + ".json", {
                "case_id": case["case_id"], "status": "RETURNED_BUT_PHASE_OR_RETENTION_FAILED",
                "call_keywords": keywords, "error": safe_error(failure.error),
                "work": work_json(value.work), "originals_retained_so_far": pins}, emergency=True))
        failure.reraise()
    row = {"case_id": case["case_id"],
           "status": "RETURNED" if expected is None else "UNEXPECTED_RETURN",
           "elapsed_ns": time.monotonic_ns() - start, "call_keywords": keywords,
           "work": work_json(value.work), "originals": pins,
           "execution_authority": value.execution_authority,
           "physical_calibration": value.physical_calibration,
           "full_host_cost": value.full_host_cost,
           "upstream_error_evidence_verified": value.upstream_error_evidence_verified}
    writer.write("candidate/" + case["case_id"] + ".json", row)
    require(expected is None, "EXPECTED_REFUSAL_RETURNED:" + case["case_id"])
    checkpoint()
    return value, row


def backend_one(case_id, backend, writer, checkpoint):
    from joint_mass_trainable_critic_v1.contract import validate
    from joint_mass_trainable_critic_v1.work import Work
    checkpoint()
    writer.event({"phase": "backend.validate.begin", "case": case_id})
    work = Work(time.monotonic_ns() + CALL_NS, BACKEND_WORK_LIMIT)
    failure, dims, report, finish_entered = Failure(), None, None, False
    try:
        dims = validate(backend, work)
        finish_entered = True
        report = work.finish()
    except BaseException as exc:
        failure.remember(exc, "backend_validate_or_finish")
    if failure.error is not None:
        failure.attempt("backend_failure_retention", lambda: writer.write(
            "postseal/" + case_id + ".backend.json", {
                "case_id": case_id, "status": "FAILED", "primary": safe_error(failure.error),
                "work": work_json(work.snapshot()), "validate_calls": 1,
                "finish_calls": int(finish_entered), "directional_moments_calls": 0},
            emergency=True))
        failure.reraise()
    row = {"case_id": case_id, "status": "PASSED", "dimensions": list(dims),
           "work": work_json(report), "validate_calls": 1, "finish_calls": 1,
           "directional_moments_calls": 0}
    try:
        writer.write("postseal/" + case_id + ".backend.json", row)
        writer.event({"phase": "backend.validate.complete", "case": case_id})
        checkpoint()
    except BaseException as exc:
        failure.remember(exc, "completed_backend_retention_or_phase")
        def completed_backend_failure():
            path = "postseal/" + case_id + ".backend.json"
            if not (writer.root / path).exists():
                writer.write(path, {**row, "status": "VALIDATED_BUT_PHASE_OR_RETENTION_FAILED",
                                    "primary": safe_error(failure.error)}, emergency=True)
        failure.attempt("completed_backend_failure_retention", completed_backend_failure)
    failure.reraise()
    return dims, row
