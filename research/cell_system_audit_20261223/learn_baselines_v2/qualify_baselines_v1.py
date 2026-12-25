"""Fixed 34-case artificial qualification. Only the reviewed runner may invoke run()."""
from fractions import Fraction
import json
from pathlib import Path
import sys
import traceback

from baseline_common import (InvalidBaselineInput, feature_rows, fraction_float64_rows,
                             target_values, theta_values)
from box_lsq import admit_solution, fit_box
from dependency_guard import activate
from qualification_cases import (BVLS_IDS, GATE_IDS, REFUSAL_IDS, REVERSE_IDS, bias_phi,
                                 bvls_case, gate_case, refusal_case, reverse_case)
from qualification_fraction import (encoded_fraction, kkt_reference, project, reverse_reference,
                                    synthetic_scores)
from qualification_io import (CallAudit, RejectNumericalAccess, require, resources,
                              source_guard, write_json)
from reverse_mode import ReverseMode

LOCK_SHA = "878fb1721785cc0417ccbaac78d70396dcb2e02eca50f933a63b441d1bdda1c7"
EXPECTED_CALLS = {"grad_factory_intents": 8, "grad_factory_returns": 8,
                  "grad_invocation_intents": 8, "grad_returns": 8,
                  "bvls_invocation_intents": 5, "bvls_returns": 5}


def verify_plan(plan):
    require([row["id"] for row in plan["reverse_ad_cases"]] == list(REVERSE_IDS), "fixed reverse roster")
    require([row["id"] for row in plan["bvls_cases"]] == list(BVLS_IDS), "fixed BVLS roster")
    require([row["id"] for row in plan["numerical_gate_cases"]] == list(GATE_IDS), "fixed gate roster")
    require(plan["input_refusals"] == list(REFUSAL_IDS), "fixed input-refusal roster")
    require(plan["planned_counts"] == {
        "actual_autograd_grad_calls": 8, "actual_scipy_bvls_calls": 5,
        "pure_numerical_gate_cases": 9, "input_refusals": 12, "total_named_cases": 34,
        "hia_f0": 0, "reader": 0, "uci_records": 0, "task_training": 0}, "frozen counts")


def verify_walsh_rank(phi):
    """Exact unweighted Gram, independent of the fixture's parity generator."""
    checked = 0
    for first in range(25):
        for second in range(first, 25):
            observed = sum((row[first] * row[second] for row in phi), Fraction())
            expected = Fraction(256) if first == second == 24 else Fraction(1, 256) if first == second else Fraction()
            require(observed == expected, "literal Walsh matrix must have full column rank")
            checked += 1
    return checked


def reverse_handler(case, directory, instance):
    report = instance.step(case["phi"], case["targets"], case["theta"], case["parent"], case["scores"])
    write_json(directory / "RAW.json", report)
    require(report["status"] == "NUMERIC_CANDIDATE_ONLY" and report["adoption_authority"] is False,
            "reverse numeric result only")
    require(report["autograd_grad_invocations"] == report["surrogate_graph_evaluations"] == 1,
            "one real AD invocation and objective evaluation")
    require(report["new_reader_calls_inside_module"] == report["new_hia_f0_calls"] == 0
            and report["reader_provenance_authenticated_here"] is False, "artificial qualification boundary")
    actual_gradient = [float.fromhex(value) for value in report["gradient_float64_hex"]]
    exact_update = [Fraction(weight, 1 << 24) - Fraction(*gradient.as_integer_ratio()) / 2
                    for weight, gradient in zip(case["theta"], actual_gradient)]
    require(report["unprojected_float64_hex"] == [float(value).hex() for value in exact_update],
            "same fixed eta and one binary64 subtraction after exact halving")
    reference = reverse_reference(case, report)
    reference["half_gradient_update_binary64_verified"] = True
    return report, reference


def bvls_handler(case, directory, dependencies):
    report = fit_box(dependencies, case["phi"], case["targets"], case["parent"])
    write_json(directory / "RAW.json", report)
    require(report["status"] == "NUMERIC_CANDIDATE_ONLY" and report["adoption_authority"] is False,
            "actual fixed BVLS solve must pass its independent numerical gate")
    require(report["solver_attempts"] == report["solver_returns"] == 1, "one actual BVLS call")
    require(report["solver_arguments"] == {"method": "bvls", "lsq_solver": "exact",
            "tol": 1e-10, "max_iter": 500, "verbose": 0}, "frozen solver arguments")
    require(report["new_training_reader_calls"] == report["new_hia_f0_calls"] == 0, "no synthetic Reader calls")
    require(report["phi_float64_hex"] == [[float(value).hex() for value in row] for row in case["phi"]],
            "same exact-to-binary64 matrix")
    require(report["fixed_generation_parent_q24"] == case["parent"]
            and report["targets"] == case["targets"], "same parent and targets")
    raw_x = report["raw_solver_result"]["x"]
    reference = kkt_reference(case["phi"], case["targets"], case["parent"], raw_x, report["independent_kkt"])
    require(reference["raw_primal_within_1e_minus12"]
            and reference["exact_projected_gradient_within_1e_minus8"], "independent exact raw KKT qualification")
    require(report["theta_q24"] == reference["independent_projected_q24"], "one exact projection of raw solver result")
    if case["expected_q24"] is not None:
        require(report["theta_q24"] == case["expected_q24"], "analytic BVLS endpoint")
    if case["id"] == "full_rank_walsh":
        reference["exact_gram_entries_checked"] = verify_walsh_rank(case["phi"])
    return report, reference


def gate_handler(case, directory):
    # admit_solution is an INTERNAL gate: construct its prevalidated phi/y/parent here.
    exact_phi = feature_rows(case["phi"], 256)
    targets = target_values(case["targets"], 256)
    parent = theta_values(case["parent"])
    phi64 = fraction_float64_rows(exact_phi)
    parent64 = [value / (1 << 24) for value in parent]
    report = admit_solution(phi64, targets, parent64, case["x"],
                            case["success"], case["status"], case["iterations"])
    write_json(directory / "RAW.json", report)
    require(report["status"] == case["expected_status"] and report["reason"] == case["expected_reason"],
            "exact declared numerical-gate outcome")
    require(report["adoption_authority"] is False, "internal numeric gate never grants adoption")
    reference = {"internal_matrix_targets_parent_prevalidated": True, "new_solver_calls": 0}
    if "independent_kkt" in report:
        reference.update(kkt_reference(case["phi"], case["targets"], case["parent"], case["x"],
                                       report["independent_kkt"]))
    if case["expected_status"] == "FAILED_NO_CANDIDATE":
        require(report["theta_q24"] is None, "rejected gate must not emit a candidate")
    else:
        require(report["raw_primal_violation"] > 0, "do not hide raw primal violation by clipping")
        require(reference["raw_primal_within_1e_minus12"]
                and reference["exact_projected_gradient_within_1e_minus8"], "small raw tolerance checked")
        require(report["theta_q24"] == case["expected_q24"] == project(case["x"]),
                "project only after raw checks")
    return report, reference


def refusal_handler(case, directory):
    sentinel = RejectNumericalAccess()
    instance = None
    try:
        if case["method"] == "reverse":
            instance = ReverseMode(sentinel)
            instance.step(case["phi"], case["targets"], case["theta"], case["parent"], case["scores"])
        else:
            fit_box(sentinel, case["phi"], case["targets"], case["parent"])
    except InvalidBaselineInput as error:
        if instance is not None:
            require(instance.gradient_attempts == instance.gradient_returns == 0, "no AD before valid input")
        report = {"status": "EXPECTED_INPUT_REFUSAL", "exception_type": type(error).__name__,
                  "message": str(error), "numerical_dependency_access": 0}
        write_json(directory / "RAW.json", report)
        return report, {"sentinel_dependency_would_raise_before_any_package_function": True,
                        "new_package_calls": 0}
    raise AssertionError("invalid input unexpectedly accepted")


def run(source, manifest, output):
    source, output = Path(source), Path(output)
    before = resources()
    dependencies = None
    audit = None
    completed = []
    failure = None
    after_dependency_verification = None
    plan = json.loads((source / "QUALIFICATION_PLAN.json").read_bytes())
    verify_plan(plan)
    write_json(output / "QUALIFICATION_BEGIN.json", {
        "schema": "hepta.learn.baselines.synthetic-begin.v1", "expected_named_cases": 34,
        "artificial_cases_only": True, "a1_reader_qualification_replaced": False,
        "public_data_reads": 0, "training_runs": 0, "reader_calls": 0, "hia_f0_calls": 0,
        "resources": before})
    try:
        dependencies = activate(source / "DEPENDENCY_LOCK.json", LOCK_SHA)
        write_json(output / "DEPENDENCIES_BEFORE.json", dependencies.provenance)
        audit = CallAudit(dependencies, output / "CALLS.jsonl")
        reverse = ReverseMode(audit.dependencies)

        def execute(case, handler):
            source_guard(source, manifest)
            directory = output / "cases" / case["group"] / case["id"]
            require(not directory.exists(), "case output is create-only")
            directory.mkdir(parents=True)
            start = resources()
            input_record = write_json(directory / "INPUT.json", case)
            key = case["group"] + "/" + case["id"]
            audit.select(key, input_record["sha256"])
            call_before = dict(audit.counts)
            try:
                report, reference = handler(case, directory)
                reference_record = write_json(directory / "REFERENCE.json", reference)
                difference = {name: audit.counts[name] - count for name, count in call_before.items()}
                expected = {name: 0 for name in EXPECTED_CALLS}
                if case["group"] == "reverse":
                    expected.update(grad_factory_intents=1, grad_factory_returns=1,
                                    grad_invocation_intents=1, grad_returns=1)
                elif case["group"] == "bvls":
                    expected.update(bvls_invocation_intents=1, bvls_returns=1)
                require(difference == expected, "exact fixed per-case package call counts")
                result = {"status": "PASS_EXPECTED_OUTCOME", "case": key, "input": input_record,
                          "reference": reference_record, "package_call_delta": difference,
                          "observed_result_status": report["status"], "before": start, "after": resources(),
                          "case_cost_excludes_prior_fixture_construction_but_total_includes_it": True}
                result_record = write_json(directory / "RESULT.json", result)
                completed.append({"case": key, "result": result_record})
            except BaseException as error:
                write_json(directory / "CASE_FAILURE.json", {
                    "status": "UNEXPECTED_FAILURE_NO_RETRY", "case": key, "type": type(error).__name__,
                    "error": str(error), "traceback": traceback.format_exc(), "calls": dict(audit.counts),
                    "before": start, "after": resources()})
                raise

        for name in REVERSE_IDS:
            case = reverse_case(name)
            case["scores"] = synthetic_scores(case["phi"], case["theta"])
            execute(case, lambda value, path: reverse_handler(value, path, reverse))
        require(reverse.gradient_attempts == reverse.gradient_returns == 8, "all eight reverse returns")
        for name in BVLS_IDS:
            execute(bvls_case(name), lambda value, path: bvls_handler(value, path, audit.dependencies))
        for name in GATE_IDS:
            execute(gate_case(name), gate_handler)
        artificial_scores = synthetic_scores(bias_phi(16), [0] * 24 + [(1 << 24) // 2])
        for name in REFUSAL_IDS:
            execute(refusal_case(name, artificial_scores), refusal_handler)
        require(len(completed) == 34 and audit.counts == EXPECTED_CALLS and audit.sequence == 42,
                "complete fixed qualification without additional package calls")
    except BaseException as error:
        failure = {"type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc()}
    finally:
        if audit is not None:
            audit.close()
        if dependencies is not None:
            try:
                after_dependency_verification = dependencies.verify_unchanged()
                write_json(output / "DEPENDENCIES_AFTER.json", {
                    "observed_original_objects_unchanged": True,
                    "actual_mapped_shared_objects_at_end": after_dependency_verification,
                    "not_a_pre_import_transitive_os_lock": True})
            except BaseException as error:
                if failure is None:
                    failure = {"type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc()}
                else:
                    failure["dependency_final_check_error"] = traceback.format_exc()
        after = resources()
        counts = dict(audit.counts) if audit is not None else {key: 0 for key in EXPECTED_CALLS}
        result = {
            "schema": "hepta.learn.baselines.synthetic-result.v1",
            "status": "PASS_ARTIFICIAL_NUMERICAL_QUALIFICATION" if failure is None else "FAIL_RETAINED_NO_RETRY",
            "expected_named_cases": 34, "completed_named_cases": len(completed), "completed": completed,
            "package_calls": counts, "call_journal_events": audit.sequence if audit else 0,
            "failure": failure, "before": before, "after": after,
            "total_wall_ns": after["wall_monotonic_ns"] - before["wall_monotonic_ns"],
            "total_process_cpu_ns": after["process_cpu_ns"] - before["process_cpu_ns"],
            "all_oracle_import_hashing_serialization_work_included_in_total": True,
            "third_party_modules_observed": sorted(name for name in sys.modules
                                                  if name in ("numpy", "scipy", "autograd")),
            "dependency_after_check_complete": after_dependency_verification is not None,
            "actual_reader_calls": 0, "actual_hia_f0_calls": 0, "uci_records_read": 0,
            "task_training_runs": 0, "actual_parameter_adoptions": 0,
            "scope": "34 fixed artificial arithmetic/admission cases only; no task utility or RSI evidence"}
        write_json(output / "QUALIFICATION_RESULT.json", result)
    return result


if __name__ == "__main__":
    raise RuntimeError("Use the separately reviewed run_qualification_v1.py with an explicit root execution GO.")
