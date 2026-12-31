"""All candidate calls precede reference import; every entered case is retained."""

from time import monotonic_ns

from .q_checks import Probe, expected_rejection, positive_structure
from .q_contract import (
    CALL_NS, CANDIDATE_LIMIT, CASE_IDS, NEGATIVE_SPECS, POSITIVE_IDS,
    POSITIVE_CHECK_CAP, REJECTION_CHECK_CAP,
)
from .q_evidence import Failure
from .q_wire import fingerprint, require, wire


def _partial(report):
    return {
        "schema": "hepta.trainable-critic-qualification.candidate-partial.v1",
        "candidate_calls_attempted": report["candidate_calls_attempted"],
        "candidate_cases": report["candidate_cases"],
        "not_entered": [name for name in CASE_IDS
                        if name not in {r["id"] for r in report["candidate_cases"]}],
        "reference_calls_attempted": 0,
        "execution_authority": "DENY_ALL",
    }


def collect(api, fixtures, admission, evidence, clock, report):
    clock.check()
    started = monotonic_ns()
    positives = fixtures.positive_fixtures()
    negatives = fixtures.rejection_fixtures()
    report["host_intervals"].append({
        "stage": "fixture_construction", "elapsed_ns": monotonic_ns() - started,
        "scope": "Includes the rejection fixture factory's internal positive construction.",
    })
    require(type(positives) is tuple and tuple(x[0] for x in positives) == POSITIVE_IDS,
            "FIXED_POSITIVE_CASE_SET")
    require(type(negatives) is tuple
            and tuple((x[0], x[2]) for x in negatives) == NEGATIVE_SPECS,
            "FIXED_REJECTION_CASE_SET")
    combined = tuple((name, fields, None, CANDIDATE_LIMIT, False)
                     for name, fields in positives) + negatives
    completed = {}
    seal_rows = []
    for index, (name, fields, expected_code, limit, preexpired) in enumerate(combined, 1):
        clock.check()
        admission.reference_absent()
        require(limit == (2100 if name == "R21_mid_second_branch_budget" else 4096),
                "FIXED_OPERATION_LIMIT")
        require(preexpired is (name == "R22_preexpired_deadline"),
                "FIXED_PREEXPIRED_CASE")
        construct_start = monotonic_ns()
        spec = api.JointDirection(**fields)
        original_input = fingerprint(spec)
        report["host_intervals"].append({
            "stage": "nominal_input:" + name,
            "elapsed_ns": monotonic_ns() - construct_start,
        })
        summary = {"id": name, "entered": True, "invocation_attempted": False,
                   "outcome": None, "passed": False, "attempts": None,
                   "completed_branches": None, "observed": None, "checks": []}
        report["candidate_cases"].append(summary)
        entered = {
            "schema": "hepta.trainable-critic-qualification.case-entered.v1",
            "id": name, "expected_code": expected_code, "operation_limit": limit,
            "preexpired": preexpired, "input": wire(spec),
            "input_identity": original_input, "oracle_imported": False,
        }
        entered_pin = evidence.put("cases/" + name + "/ENTERED.json", entered, clock)
        seal_rows.append(entered_pin)
        probe = Probe(summary["checks"],
                      POSITIVE_CHECK_CAP if expected_code is None else REJECTION_CHECK_CAP,
                      clock)
        failure = Failure()
        record = {"schema": "hepta.trainable-critic-qualification.case-observed.v1",
                  "id": name, "result": None, "error": None,
                  "input_before": original_input, "input_after": None,
                  "requested_deadline_ns": None, "candidate_call_ns": None,
                  "work": None, "semantic_checks": summary["checks"]}
        result = call_error = call_tb = None
        try:
            clock.check()
            deadline = 0 if preexpired else min(clock.deadline_ns, monotonic_ns() + CALL_NS)
            record["requested_deadline_ns"] = deadline
            call_start = monotonic_ns()
            summary["invocation_attempted"] = True
            report["candidate_calls_attempted"] += 1
            try:
                result = api.directional_moments(
                    spec, deadline_ns=deadline, operation_limit=limit)
            except BaseException as error:
                call_error, call_tb = error, error.__traceback__
                expected_type = (api.SensitivityDeadline if expected_code == "DEADLINE"
                                 else api.SensitivityError)
                if (expected_code is None or type(error) is not expected_type
                        or error.code != expected_code):
                    failure.remember("candidate.call", error)
            finally:
                try:
                    record["candidate_call_ns"] = monotonic_ns() - call_start
                except BaseException as error:
                    failure.remember("candidate.timing", error)
            if call_error is not None:
                outcome = Failure()
                outcome.remember("candidate.call", call_error)
                record["error"] = outcome.snapshot()["primary"]
                summary["outcome"] = "RAISED"
                if type(call_error) in (api.SensitivityError, api.SensitivityDeadline):
                    record["work"] = wire(call_error.work)
                    summary["attempts"] = call_error.work.attempts
                    summary["completed_branches"] = call_error.work.completed_branches
                if (expected_code is None or type(call_error) is not
                        (api.SensitivityDeadline if expected_code == "DEADLINE"
                         else api.SensitivityError)
                        or call_error.code != expected_code):
                    raise call_error.with_traceback(call_tb)
                failure.raise_first()
                expected_rejection(probe, api, call_error, name,
                                   expected_code, deadline, limit)
            else:
                summary["outcome"] = "RETURNED"
                record["result"] = wire(result)
                failure.raise_first()
                if expected_code is not None:
                    raise AssertionError("EXPECTED_REJECTION_RETURNED:" + name)
                positive_structure(probe, api, result, spec, deadline)
                record["work"] = wire(result.work)
                summary["attempts"] = result.work.attempts
                summary["completed_branches"] = result.work.completed_branches
            clock.check()
            after = fingerprint(spec)
            record["input_after"] = after
            probe.check("INPUT_UNCHANGED", after == original_input)
            admission.reference_absent()
        except BaseException as error:
            failure.remember("candidate.case:" + name, error)
        finally:
            # Retention is bounded by the outer supervisor even after phase expiry.
            try:
                record["failure"] = failure.snapshot()
                observed = evidence.preserve("cases/" + name + "/OBSERVED.json", record, failure)
                if observed is not None:
                    seal_rows.append(observed)
                    summary["observed"] = observed
                summary["passed"] = failure.primary is None
                evidence.preserve("partial/candidate_" + format(index, "02d") + ".json",
                                  _partial(report), failure)
                summary["passed"] = failure.primary is None
            except BaseException as error:
                failure.remember("candidate.finalization:" + name, error)
            failure.raise_first()
        clock.check()
        if expected_code is None:
            completed[name] = {
                "fields": fields, "spec": spec, "result": result,
                "input_identity": original_input,
            }
    require(report["candidate_calls_attempted"] == 32, "CANDIDATE_CALL_COUNT")
    require(len(completed) == 10 and all(r["passed"] for r in report["candidate_cases"]),
            "CANDIDATE_COMPLETE_SET")
    require(all(type(r["attempts"]) is int for r in report["candidate_cases"]),
            "ALL_WORK_OBSERVED")
    report["candidate_work_attempts"] = sum(r["attempts"] for r in report["candidate_cases"])
    require(report["candidate_work_attempts"] <= 32 * CANDIDATE_LIMIT,
            "CANDIDATE_TOTAL_WORK_CAP")
    admission.reference_absent()
    clock.check()
    return completed, seal_rows
