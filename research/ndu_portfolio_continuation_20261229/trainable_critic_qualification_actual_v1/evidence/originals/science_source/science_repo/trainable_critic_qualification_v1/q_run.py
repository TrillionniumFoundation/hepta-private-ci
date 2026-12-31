"""One complete candidate phase, seal, then one independent reference phase."""

from time import monotonic_ns, process_time_ns

from .q_admission import Admission
from .q_collect import collect
from .q_contract import CASE_IDS, NORMAL_FILES, POSITIVE_IDS
from .q_oracle import run_references
from .q_wire import require


def initial_report():
    return {
        "schema": "hepta.trainable-critic-qualification.v1",
        "status": "ENTERED", "passed": False,
        "candidate_calls_attempted": 0, "reference_calls_attempted": 0,
        "candidate_work_attempts": None, "reference_arithmetic_steps": None,
        "candidate_cases": [], "reference_cases": [], "host_intervals": [],
        "candidate_seal": None, "reference_seal": None,
        "source_before_after_same": None, "module_before_after_same": None,
        "candidate_before_reference": False, "gates": {},
        "full_host_cost": None, "physical_calibration": None,
        "validation_fraction_primitive_count": None,
        "validation_cost_scope": "Comparison and retention costs are in host wall/CPU intervals; they are not candidate Work or reference arithmetic_steps.",
        "execution_authority": "DENY_ALL",
        "scientific_scope": "Fixed finite joint-mass and affine quadratic-critic rational sensitivity only.",
        "zero_call_scope": {
            "ndu_roots": 0, "sqrt": 0, "decimal": 0, "finite_differences": 0,
            "autograd": 0, "models": 0, "media": 0, "sampling": 0,
        },
        "coverage_limits": [
            "R22 covers only a pre-expired core deadline, not late partial timing.",
            "R01 covers bool, not every non-Fraction type.",
            "Ten fixed directions do not exhaust every Jacobian column.",
            "Zero first-order mass may still be born at order two.",
            "No physical P calibration, encoder/HCSN update or owner execution.",
        ],
    }


def run(source_root, freeze_path, freeze_sha256, evidence, clock, report):
    host_start, cpu_start = monotonic_ns(), process_time_ns()
    admission = Admission(source_root, freeze_path, freeze_sha256, clock)
    before = admission.snapshot_sources()
    admission.own_modules()
    api, fixtures = admission.load_core_and_fixtures()
    modules_before = admission.snapshot_modules()
    evidence.put("SOURCE_BEFORE.json", {"source": before, "modules": modules_before}, clock)
    report["host_intervals"].append({
        "stage": "source_and_module_admission",
        "elapsed_ns": monotonic_ns() - host_start,
        "cpu_ns": process_time_ns() - cpu_start,
    })
    candidate_start = monotonic_ns()
    completed, _ = collect(api, fixtures, admission, evidence, clock, report)
    report["host_intervals"].append({
        "stage": "candidate_phase_including_fixture_check_retention",
        "elapsed_ns": monotonic_ns() - candidate_start,
    })
    clock.check()
    admission.reference_absent()
    candidate_files = evidence.inventory(clock)
    require(len(candidate_files) == 97, "CANDIDATE_SEAL_FILE_COUNT")
    require(tuple(row["id"] for row in report["candidate_cases"]) == CASE_IDS,
            "CANDIDATE_CASE_ORDER")
    seal = {
        "schema": "hepta.trainable-critic-qualification.candidate-seal.v1",
        "candidate_calls_attempted": 32, "positive_returns": 10,
        "expected_rejections": 22, "case_ids": list(CASE_IDS),
        "all_cases_passed": True, "oracle_module_not_imported": True,
        "files": candidate_files, "seal_started_ns": monotonic_ns(),
        "execution_authority": "DENY_ALL",
    }
    case_pin = evidence.put("CASE_SEAL.json", seal, clock)
    report["candidate_seal"] = case_pin
    candidate_sealed_rows = candidate_files + [case_pin]
    sealed_ns = monotonic_ns()
    require(admission.snapshot_sources() == before, "SOURCE_DRIFT_BEFORE_REFERENCE")
    require(admission.snapshot_modules() == modules_before, "MODULE_DRIFT_BEFORE_REFERENCE")
    import_start = monotonic_ns()
    oracle = admission.load_reference(evidence, candidate_sealed_rows)
    reference_modules = admission.snapshot_modules()
    evidence.put("REFERENCE_MODULE.json", {
        "candidate_seal": case_pin, "candidate_seal_completed_ns": sealed_ns,
        "reference_import_started_ns": import_start,
        "reference_import_completed_ns": monotonic_ns(),
        "modules": reference_modules,
    }, clock)
    require(import_start >= sealed_ns, "REFERENCE_IMPORT_ORDER")
    report["candidate_before_reference"] = True
    reference_start = monotonic_ns()
    run_references(oracle, completed, evidence, clock, report)
    report["host_intervals"].append({
        "stage": "reference_phase_including_checks_retention",
        "elapsed_ns": monotonic_ns() - reference_start,
    })
    evidence.verify(candidate_sealed_rows, clock)
    reference_files = [row for row in evidence.inventory(clock)
                       if row["path"].startswith("reference/")
                       or row["path"].startswith("partial/reference_")
                       or row["path"] == "REFERENCE_MODULE.json"]
    require(len(reference_files) == 31, "REFERENCE_SEAL_FILE_COUNT")
    reference_pin = evidence.put("REFERENCE_SEAL.json", {
        "schema": "hepta.trainable-critic-qualification.reference-seal.v1",
        "candidate_seal": case_pin, "reference_calls_attempted": 10,
        "positive_case_ids": list(POSITIVE_IDS), "files": reference_files,
        "exact_comparisons_passed": True, "execution_authority": "DENY_ALL",
    }, clock)
    report["reference_seal"] = reference_pin
    after = admission.snapshot_sources()
    modules_after = admission.snapshot_modules()
    evidence.put("SOURCE_AFTER.json", {"source": after, "modules": modules_after}, clock)
    report["source_before_after_same"] = before == after
    report["module_before_after_same"] = reference_modules == modules_after
    gates = {
        "candidate_32": report["candidate_calls_attempted"] == 32,
        "positive_10": sum(row["outcome"] == "RETURNED" for row in report["candidate_cases"]) == 10,
        "rejected_22": sum(row["outcome"] == "RAISED" for row in report["candidate_cases"]) == 22,
        "reference_10": report["reference_calls_attempted"] == 10,
        "all_candidate_checks": all(row["passed"] for row in report["candidate_cases"]),
        "all_reference_checks": all(row["passed"] for row in report["reference_cases"]),
        "source_unchanged": report["source_before_after_same"],
        "modules_unchanged": report["module_before_after_same"],
        "candidate_before_reference": report["candidate_before_reference"],
        "scope_deny_all": report["execution_authority"] == "DENY_ALL",
    }
    report["gates"] = gates
    require(all(value is True for value in gates.values()), "QUALIFICATION_GATE")
    clock.check()
    report["checked_before_finalization_ns"] = monotonic_ns()
    report["status"] = "NUMERICAL_CHECKS_COMPLETE"
    report["expected_normal_file_count"] = len(NORMAL_FILES)
    return report
