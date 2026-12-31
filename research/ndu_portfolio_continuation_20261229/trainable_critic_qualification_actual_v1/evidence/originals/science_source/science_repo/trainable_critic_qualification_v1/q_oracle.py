"""Ten independent degree-five evaluations after the full candidate seal."""

from time import monotonic_ns

from .q_checks import Probe
from .q_compare import reference_comparison
from .q_contract import (CALL_NS, POSITIVE_IDS, REFERENCE_LIMIT,
                         REFERENCE_CHECK_CAP, REFERENCE_TOTAL_STEPS)
from .q_evidence import Failure
from .q_wire import fingerprint, require, wire


def run_references(oracle, completed, evidence, clock, report):
    seal_rows = []
    for index, name in enumerate(POSITIVE_IDS, 1):
        clock.check()
        saved = completed[name]
        fields = saved["fields"]
        kwargs = {key: fields[key] for key in (
            "belief", "kernel", "belief_direction", "kernel_direction", "critics",
            "critic_direction")}
        summary = {"id": name, "entered": True, "invocation_attempted": False,
                   "passed": False, "arithmetic_steps": None, "observed": None,
                   "checks": []}
        report["reference_cases"].append(summary)
        entered = {
            "schema": "hepta.trainable-critic-qualification.reference-entered.v1",
            "id": name, "input": wire(kwargs),
            "candidate_input_identity": saved["input_identity"],
            "candidate_seal": report["candidate_seal"],
            "reference_call_limit": REFERENCE_LIMIT,
        }
        seal_rows.append(evidence.put(
            "reference/" + name + "/ENTERED.json", entered, clock))
        failure = Failure()
        probe = Probe(summary["checks"], REFERENCE_CHECK_CAP, clock)
        record = {"schema": "hepta.trainable-critic-qualification.reference-observed.v1",
                  "id": name, "reference": None, "error": None,
                  "requested_deadline_ns": None, "reference_call_ns": None,
                  "checks": summary["checks"], "input_after": None}
        try:
            clock.check()
            deadline = min(clock.deadline_ns, monotonic_ns() + CALL_NS)
            record["requested_deadline_ns"] = deadline
            summary["invocation_attempted"] = True
            report["reference_calls_attempted"] += 1
            started = monotonic_ns()
            try:
                reference = oracle.polynomial_reference(**kwargs, deadline_ns=deadline)
            except BaseException as error:
                failure.remember("reference.call:" + name, error)
                raise
            finally:
                try:
                    record["reference_call_ns"] = monotonic_ns() - started
                except BaseException as error:
                    failure.remember("reference.timing:" + name, error)
            record["reference"] = wire(reference)
            failure.raise_first()
            probe.check("REFERENCE_RESULT_TYPE", type(reference) is dict)
            reference_comparison(probe, name, saved["result"], reference, fields)
            summary["arithmetic_steps"] = reference["arithmetic_steps"]
            after = fingerprint(saved["spec"])
            record["input_after"] = after
            probe.check("REFERENCE_INPUT_UNCHANGED", after == saved["input_identity"])
            clock.check()
        except BaseException as error:
            failure.remember("reference.call-or-check:" + name, error)
            try:
                original = Failure()
                original.remember("reference.call-or-check:" + name, error)
                record["error"] = original.snapshot()["primary"]
                if type(error) in (oracle.ReferenceFailure, oracle.ReferenceDeadline):
                    summary["arithmetic_steps"] = error.steps
            except BaseException as secondary:
                failure.remember("reference.error-retention:" + name, secondary)
        finally:
            try:
                record["failure"] = failure.snapshot()
                observed = evidence.preserve(
                    "reference/" + name + "/OBSERVED.json", record, failure)
                if observed is not None:
                    summary["observed"] = observed
                    seal_rows.append(observed)
                summary["passed"] = failure.primary is None
                partial = {
                    "schema": "hepta.trainable-critic-qualification.reference-partial.v1",
                    "candidate_seal": report["candidate_seal"],
                    "reference_calls_attempted": report["reference_calls_attempted"],
                    "reference_cases": report["reference_cases"],
                    "not_entered": [x for x in POSITIVE_IDS
                                    if x not in {r["id"] for r in report["reference_cases"]}],
                    "execution_authority": "DENY_ALL",
                }
                evidence.preserve("partial/reference_" + format(index, "02d") + ".json",
                                  partial, failure)
                summary["passed"] = failure.primary is None
            except BaseException as error:
                failure.remember("reference.finalization:" + name, error)
            failure.raise_first()
        clock.check()
    require(report["reference_calls_attempted"] == 10
            and len(report["reference_cases"]) == 10
            and all(row["passed"] for row in report["reference_cases"]),
            "REFERENCE_COMPLETE_SET")
    report["reference_arithmetic_steps"] = sum(
        row["arithmetic_steps"] for row in report["reference_cases"])
    require(report["reference_arithmetic_steps"] == REFERENCE_TOTAL_STEPS,
            "REFERENCE_TOTAL_EXACT_WORK")
    return seal_rows
