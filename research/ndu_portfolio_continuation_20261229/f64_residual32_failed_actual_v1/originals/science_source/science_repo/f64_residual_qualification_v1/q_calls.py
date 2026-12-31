"""Exactly one original call per case; preserve the first exception before diagnostics."""
import time
from .q_capture import retain_return, work_snapshot
from .q_inputs import snapshot
from .q_io import Failure, diagnostic, pin_bytes, require


def call_one(cid, case, api, original, writer, checkpoint, live):
    checkpoint()
    keywords = {"deadline_ns": time.monotonic_ns() + 5000000000, "operation_limit": 4096}
    keywords.update(dict(case.call_overrides))
    enter = {"case_id": cid, "name": case.name, "call_ordinal": live["attempted_calls"] + 1,
             "keywords": keywords, "expected_error": case.expected_error,
             "input": pin_bytes(original), "monotonic_ns": time.monotonic_ns()}
    writer.write("cases/" + cid + "/ENTER.json", enter)
    checkpoint()
    row = {"case_id": cid, "name": case.name, "call_ordinal": enter["call_ordinal"],
           "keywords": keywords, "expected_error": case.expected_error,
           "input_before": pin_bytes(original), "status": "ENTERED"}
    live["active_case"], live["active_observation"] = cid, row
    failure, result, error, expected_refusal = Failure(), None, None, False
    try:
        start = time.monotonic_ns()
        live["attempted_calls"] += 1
        try:
            result = api.enclose_residual(case.problem, **keywords)
        except BaseException as exc:
            failure.remember(exc, "candidate_exception_before_retention")
            error = exc
        row["caller_elapsed_ns_excludes_retention"] = time.monotonic_ns() - start
        if error is None:
            row["returned"] = retain_return(result, api, writer, cid)
            row["status"] = "RETURNED"
            live["returned_calls"] += 1
            require(case.expected_error is None, "UNEXPECTED_RETURN_FOR_REJECTION:" + cid)
        else:
            expected_type = api.ResidualDeadline if cid == "R22" else api.ResidualError
            expected_refusal = (case.expected_error is not None and type(error) is expected_type
                                and error.code == case.expected_error)
            nominal = type(error) in (api.ResidualError, api.ResidualDeadline)
            err = {"case_id": cid, "exact_type": type(error).__name__,
                   "code": error.code if nominal else None,
                   "work": work_snapshot(error.work, api) if nominal else None,
                   "trace": diagnostic(error), "expected_refusal": expected_refusal,
                   "full_exception_object_retained_in_process": True,
                   "arbitrary_message_not_formatted": True}
            row["error"] = writer.write("cases/" + cid + "/ERROR.json", err, emergency=True)
            row["status"] = "EXPECTED_REFUSAL" if expected_refusal else "UNEXPECTED_EXCEPTION"
            row["work"] = err["work"]
            live["exception_calls"] += 1
            if expected_refusal:
                # Only an exactly matched, successfully retained intentional refusal is discharged.
                failure = Failure()
        after = snapshot(case, api, live)
        row["input_after"] = pin_bytes(after)
        row["input_unchanged"] = after == original
        require(after == original, "CALL_INPUT_CHANGED:" + cid)
        writer.write("cases/" + cid + "/CASE.json", row, emergency=True)
    except BaseException as exc:
        failure.remember(exc, "current_case_retention")
    if failure.error is not None:
        failure.attempt("case_retention_failure", lambda: writer.write(
            "cases/" + cid + "/RETENTION_FAILURE.json",
            {"case_id": cid, "failure": failure.report(),
             "no_new_candidate_after_this_failure": True}, emergency=True))
        failure.reraise()
    require(error is None or expected_refusal, "UNEXPECTED_OUTCOME")
    live["completed_cases"].append(cid)
    live["active_case"] = None
    live["active_observation"] = None
    checkpoint()
    return row
