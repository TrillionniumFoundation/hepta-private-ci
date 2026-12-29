"""One fixed saved-data enclosure entry. No control solve, model, or training."""
import argparse
import hashlib
import json
from pathlib import Path
from time import monotonic

from enclosure.arithmetic import Interval, MAX_INTEGER_BITS, MAX_OPERATIONS, PRECISION, SCALE, Work
from enclosure.constants import bounds
from enclosure.model import evaluate_saved
from enclosure.transcendental import EXP_DEGREE, LOG_TERMS, MAX_ABS_ARGUMENT
from interval_checks import run_auxiliary
from interval_config import (AUXILIARY, CASES, CASE_SECONDS, CORE_RECORDS,
                             EXPECTED_PRECISION, FROZEN_FILES, INPUT_FILES,
                             MAIN_SECONDS, MAX_WORK_CHECKPOINTS,
                             ORIGINAL_GAP_THRESHOLD, OUTPUTS, PLAN, RUNTIME_FILES, SCHEMA)
from interval_evidence import Evidence, clean, error_info, no_duplicates, reject_constant


def parse_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicates,
                      parse_constant=reject_constant)


def verify_inputs(evidence, freeze_path, freeze_sha, deadline, binding):
    freeze_size = freeze_path.lstat().st_size
    raw = evidence.read(freeze_path, {"bytes": freeze_size, "sha256": freeze_sha}, deadline)
    freeze = parse_json(raw)
    if freeze.get("schema") != "ndu.saved-control.interval-runner-source-freeze.v1":
        raise ValueError("source freeze schema")
    rows = freeze["files"]
    if (len(rows) != len(FROZEN_FILES) or
            len({r["path"] for r in rows}) != len(rows) or
            {r["path"] for r in rows} != set(FROZEN_FILES)):
        raise ValueError("exact source/input allowlist required")
    binding.update(source_freeze={"bytes": len(raw), "sha256": freeze_sha},
                   core_bundle=freeze["core_bundle"], files=[])
    data = {}
    for row in rows:
        relative = row["path"]
        body = evidence.read(freeze_path.parent / relative, row, deadline)
        data[relative] = body
        binding["files"].append({"path": relative, "bytes": len(body),
                                 "sha256": hashlib.sha256(body).hexdigest()})
    core = parse_json(data["CORE_SOURCE_FREEZE.json"])
    by_name = {r["path"]: r for r in rows}
    for old in core["members"]:
        current = by_name[old["path"]]
        if current != old:
            raise ValueError("reviewed core member pin changed")
    method = parse_json(data["METHOD.json"])
    if (method["cases"] != [r[0] for r in CASES]
            or method["precision_bits"] != EXPECTED_PRECISION
            or method["exp_degree"] != 32 or method["log1p_terms"] != 64
            or method["max_abs_exp_argument"] != 128
            or method["interval_forward_calls"] != 4):
        raise ValueError("fixed method changed")
    if (PRECISION, EXP_DEGREE, LOG_TERMS, MAX_ABS_ARGUMENT,
            MAX_OPERATIONS, MAX_INTEGER_BITS) != (160, 32, 64, 128, 2_000_000, 4096):
        raise ValueError("reviewed arithmetic constants changed")
    candidates = []
    for (name, size, sha), relative in zip(CASES, INPUT_FILES):
        body = data[relative]
        if len(body) != size or hashlib.sha256(body).hexdigest() != sha:
            raise ValueError("predeclared candidate identity mismatch")
        candidate = parse_json(body)
        if (candidate.get("schema") != "ndu.multi-target-initial-afw.v1"
                or candidate.get("complete") is not True
                or candidate.get("status") != "ObservedGapAccepted"
                or candidate.get("first_error") is not None):
            raise ValueError("original completed candidate record required")
        if candidate["declared_initial_state"] != candidate["profile"]["initial"]:
            raise ValueError("original initial-state fields disagree")
        candidates.append(candidate)
    binding["complete"] = True
    return candidates


def returned_state(value):
    if type(value) is Interval:
        return value.wire()
    if type(value) is list:
        return [returned_state(v) for v in value]
    if type(value) is dict:
        return {k: returned_state(v) for k, v in value.items()}
    raise TypeError("unexpected returned core state")


def endpoints(value):
    if value["denominator_power_of_two"] != PRECISION:
        raise ValueError("interval wire precision")
    low, high = int(value["lower_integer"]), int(value["upper_integer"])
    if low > high or max(abs(low).bit_length(), abs(high).bit_length()) > MAX_INTEGER_BITS:
        raise ValueError("interval wire order/bit bound")
    return low, high


def certificate(forward, constants):
    gap_low, gap_high = endpoints(forward["full_support_gap"])
    mu_low, mu_high = endpoints(constants["mu_F"])
    mixed_low, mixed_high = endpoints(constants["mixed_hessian_bound"])
    _, distance_high = endpoints(constants["full_control_distance_upper"])
    _, error_z_high = endpoints(forward["saved_initial_partial_error_l2_upper"])
    _, envelope_high = endpoints(constants["saved_initial_envelope_gradient_error_upper"])
    if min(gap_low, mixed_low, distance_high, error_z_high, envelope_high) < 0 or mu_low <= 0:
        raise ValueError("required nonnegative/positive certificate bounds unavailable")
    if len(forward["root_records"]) != 5 or len(forward["control_gradient"]) != 5:
        raise ValueError("complete five-root/twenty-control enclosure required")
    if any(len(row) != 4 for row in forward["control_gradient"]):
        raise ValueError("four controls per row")
    numerator, denominator = ORIGINAL_GAP_THRESHOLD.as_integer_ratio()
    meets = gap_high*denominator <= numerator*SCALE
    return {
        "all_integer_bounds_have_denominator_power_of_two": PRECISION,
        "gamma_upper_integer": str(gap_high), "mu_F_positive_lower_integer": str(mu_low),
        "mixed_hessian_upper_integer": str(mixed_high),
        "control_distance_upper_integer": str(distance_high),
        "saved_z_numerical_error_upper_integer": str(error_z_high),
        "saved_z_optimized_envelope_error_upper_integer": str(envelope_high),
        "distance_formula": "sqrt(Gamma / (2 * mu_F))",
        "saved_z_error_formula": "L * sqrt(Gamma / (2 * mu_F)) + numerical_error_z",
        "threshold": {"binary64_hex": ORIGINAL_GAP_THRESHOLD.hex(),
                      "numerator": str(numerator), "denominator": str(denominator)},
        "certified_gap_meets_original_observed_threshold": meets,
        "zero_service_exact_optimum": forward["zero_service_exact_optimum"],
        "scope": "declared fixed law/fee/clock/targets and complete two-date feasible control set",
        "encoder_or_neural_jacobian_error_included": False,
        "alpha_saved_floating_comparison": False,
    }


def run_case(row, candidate, evidence, deadline, counts):
    row["attempted"] = True
    row["saved_observations"] = {
        "value": candidate["final"]["value"],
        "gamma_full": candidate["final"]["gamma_full"],
        "original_status": candidate["status"],
        "original_final_gate": candidate["final_gate"],
        "premise": False,
    }
    started = monotonic()
    work = Work(seconds=max(0.0, min(CASE_SECONDS, deadline-started)))
    row["stage"] = "saved_forward"
    counts["saved_forward_attempts"] += 1
    try:
        forward, state = evaluate_saved(candidate, work)
        row["forward"] = forward
        row["returned_state"] = returned_state(state)
        counts["saved_forward_completed"] += 1
        counts["root_records_returned"] += len(forward["root_records"])
        row["stage"] = "constants"
        counts["constant_bound_attempts"] += 1
        constant_bounds = bounds(state, work)
        row["constants"] = constant_bounds
        counts["constant_bound_completed"] += 1
        row["certificate"] = certificate(forward, constant_bounds)
        row["complete"] = True
        row["passed"] = row["certificate"]["certified_gap_meets_original_observed_threshold"]
        row["stage"] = "returned"
    except BaseException as error:
        row["first_error"] = evidence.error("case:" + row["name"], error)
    finally:
        row["wall_seconds"] = monotonic()-started
        try:
            row["work"] = work.report()
        except BaseException as later:
            row["work_report_error"] = evidence.error("case:" + row["name"] + ":work-report", later)
            row["complete"] = row["passed"] = False
    row["unreturned_core_local_root_records_available"] = False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    started = monotonic()
    deadline = started + MAIN_SECONDS
    evidence = Evidence(args.output)
    binding = {"complete": False, "source_freeze": None, "files": [], "first_error": None}
    auxiliary = {"complete": False, "passed": False, "groups": [], "not_attempted": True}
    rows = [{"name": name, "input": {"bytes": size, "sha256": sha},
             "attempted": False, "complete": False, "passed": False,
             "stage": "not_attempted", "first_error": None,
             "forward": None, "constants": None, "certificate": None, "work": None}
            for name, size, sha in CASES]
    counts = {"saved_forward_attempts": 0, "saved_forward_completed": 0,
              "constant_bound_attempts": 0, "constant_bound_completed": 0,
              "root_records_returned": 0, "new_control_solves": 0,
              "new_root_searches": 0, "model_calls": 0, "training_updates": 0}
    result = {"schema": SCHEMA, "complete": False, "passed": False,
              "plan": PLAN, "counts": counts, "cases": rows,
              "auxiliary": auxiliary, "input_binding": binding,
              "first_error": None, "checkpoint_calls_total": None}
    try:
        freeze = Path(args.source_freeze).resolve(strict=True)
        candidates = verify_inputs(evidence, freeze, args.freeze_sha256, deadline, binding)
        evidence.write("INPUT_BINDING.json", binding)
        auxiliary["not_attempted"] = False
        run_auxiliary(evidence, deadline, auxiliary)
        evidence.write("AUXILIARY.json", auxiliary)
        for row, candidate in zip(rows, candidates):
            if monotonic() >= deadline:
                row["not_attempted_reason"] = "fixed main scientific deadline"
                if "deadline_error" not in result:
                    result["deadline_error"] = evidence.error(
                        "qualification:fixed-deadline", TimeoutError(row["not_attempted_reason"]))
            else:
                run_case(row, candidate, evidence, deadline, counts)
            evidence.write(row["name"] + ".enclosure.json", row)
        reports = [r["work"] for r in rows if r["work"] is not None]
        if auxiliary.get("work") is not None:
            reports.append(auxiliary["work"])
        reports.extend(auxiliary.get("foreign_work", []))
        result["checkpoint_calls_total"] = sum(r["operation_calls"] for r in reports)
        if result["checkpoint_calls_total"] > MAX_WORK_CHECKPOINTS:
            raise RuntimeError("frozen aggregate explicit-checkpoint cap")
        result["complete"] = auxiliary["complete"] and all(r["complete"] for r in rows)
        result["passed"] = result["complete"] and auxiliary["passed"] and all(r["passed"] for r in rows)
    except BaseException as error:
        result["fatal_error"] = evidence.error("qualification", error)
    finally:
        result["first_error"] = evidence.first_error
        result["cleanup_errors"] = evidence.cleanup_errors
        result["elapsed_main_seconds"] = monotonic()-started
        result["io_before_result_write"] = evidence.report()
        result["result_own_write_identity_is_owned_by_outer_capture"] = True
        try:
            evidence.write("RESULT.json", result)
        except BaseException as later:
            evidence.error("result-write", later)
            result["complete"] = result["passed"] = False
            print(json.dumps({"first_error": evidence.first_error,
                              "cleanup_errors": evidence.cleanup_errors}), flush=True)
    print(json.dumps({"schema": SCHEMA, "complete": result["complete"],
                      "passed": result["passed"], "counts": counts,
                      "checkpoint_calls_total": result["checkpoint_calls_total"],
                      "written_bytes": evidence.written_bytes,
                      "first_error": evidence.first_error}, sort_keys=True), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
