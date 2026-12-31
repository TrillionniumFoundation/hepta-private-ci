"""Post-seal reference calls and conservative interval coverage, without retries."""

from dataclasses import asdict
from fractions import Fraction
import time
from .q_contract import CALL_NS, COMPARISON_WIRE_BITS, REFERENCE_WIRE_BITS
from .q_checks import reference_checks
from .q_io import Failure, require, safe_error, wire


def compare(candidate, reference) -> dict:
    dp = max(sum(abs(a - b) for a, b in zip(row_a, row_b)) / 2
             for row_a, row_b in zip(candidate.transition, reference.transition_center))
    df = max(sum(abs(a - b) for a, b in zip(row_a, row_b))
             for row_a, row_b in zip(candidate.direction, reference.direction_center))
    zero = Fraction(0)
    plo, phi = max(zero, dp - reference.transition_norm_tail / 2), dp + reference.transition_norm_tail / 2
    flo, fhi = max(zero, df - reference.direction_norm_tail), df + reference.direction_norm_tail
    p_covered = phi <= candidate.row_total_variation_bound
    f_covered = fhi <= candidate.direction_row_l1_bound
    return {"transition_center_distance": dp, "transition_error_lower": plo,
            "transition_error_upper": phi, "direction_center_distance": df,
            "direction_error_lower": flo, "direction_error_upper": fhi,
            "transition_upper_covered": p_covered, "direction_upper_covered": f_covered,
            "transition_lower_exceeds_bound": plo > candidate.row_total_variation_bound,
            "direction_lower_exceeds_bound": flo > candidate.direction_row_l1_bound,
            "status": "PASS" if p_covered and f_covered else "INCONCLUSIVE",
            "used_intersection_as_coverage": False, "reference_norm_tail_multiplied_by_states": False,
            "additional_candidate_or_reference_calls": 0}


def run_references(module, positives, candidates, candidate_pins, seal_pin, writer, checkpoint):
    refs, original_pins, comparison_pins, checks = {}, [], [], []
    candidate_by_name = {r["path"].split("/")[-1][:-5]: r for r in candidate_pins}
    for fixture in positives:
        checkpoint()
        deadline = time.monotonic_ns() + CALL_NS
        writer.event({"stage": "reference", "case_id": fixture.case_id, "event": "ENTER",
                      "candidate_seal_sha256": seal_pin["sha256"], "deadline_ns": deadline,
                      "operation_limit": 76000})
        record = {"schema": "hepta.uniformization-qualification.reference-original.v1",
                  "case_id": fixture.case_id, "candidate_seal_sha256": seal_pin["sha256"],
                  "deadline_ns": deadline, "operation_limit": 76000,
                  "inputs": "original fixture Q,D,h only"}
        try:
            value = module.block_reference(fixture.generator, fixture.direction, fixture.horizon,
                                           deadline_ns=deadline, operation_limit=76000)
        except BaseException as exc:
            failure = Failure()
            failure.remember(exc, "reference_call")
            failure.attempt("reference_exception_diagnostic", lambda: record.update({
                "outcome": "RAISE", "exception": safe_error(exc)}))
            if hasattr(exc, "work"):
                failure.attempt("reference_work_diagnostic",
                                lambda: record.update({"work": wire(asdict(exc.work), REFERENCE_WIRE_BITS)}))
            failure.attempt("retain_reference_exception",
                            lambda: writer.write("reference/" + fixture.case_id + ".json", record, emergency=True))
            failure.reraise()
        record.update({"outcome": "RETURN", "result": wire(asdict(value), REFERENCE_WIRE_BITS)})
        pin = writer.write("reference/" + fixture.case_id + ".json", record)
        writer.event({"stage": "reference", "case_id": fixture.case_id, "event": "RETURN", "result": pin})
        receipt = reference_checks(value, fixture, module.BlockReference, deadline)
        comparison = compare(candidates[fixture.case_id], value)
        comparison_pin = writer.write("comparison/" + fixture.case_id + ".json", {
            "schema": "hepta.uniformization-qualification.comparison.v1", "case_id": fixture.case_id,
            "candidate": candidate_by_name[fixture.case_id], "reference": pin,
            "comparison": wire(comparison, COMPARISON_WIRE_BITS)})
        refs[fixture.case_id] = value
        original_pins.append(pin)
        comparison_pins.append(comparison_pin)
        checks.append({"case_id": fixture.case_id, **receipt, "coverage_status": comparison["status"]})
    require(len(refs) == 9 and writer.sequence == 82, "REFERENCE_COUNTS")
    require(sum(x.work.completed_operations for x in refs.values()) == 171212, "TOTAL_REFERENCE_WORK")
    return refs, original_pins, comparison_pins, checks
