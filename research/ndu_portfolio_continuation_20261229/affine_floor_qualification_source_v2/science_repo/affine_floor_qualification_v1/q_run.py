"""Fixed calls, durable complete seal, then and only then checker import."""
import importlib
import sys
from time import monotonic_ns

from .q_admission import modules
from .q_contract import (CASE_IDS, CHECKER_MODULES, COUNT, EXPECTED_ATTEMPTS,
                         EXPECTED_COMPLETED, POSITIVE_IDS, PRESEAL_FILES)
from .q_io import identity

def checker_loaded():
    return [name for name in sys.modules if name in
            {"affine_floor_qualification_v1." + module for module in CHECKER_MODULES}]

def collect(root, source_record, originals, failure, clock):
    if checker_loaded():
        raise RuntimeError("independent checker imported before candidate originals")
    from .q_calls import one
    from .q_fixtures import build_cases
    from .q_guard import EntryGuard
    guard = EntryGuard(root)
    rows = []
    try:
        guard.install()
        clock.check()
        cases = build_cases()
        if tuple(case.case_id for case in cases) != CASE_IDS or len(cases) != COUNT:
            raise AssertionError("fixed case identities")
        declaration = {
            "schema": "floor35.fixture-declaration.v1",
            "cases": [{"case_id": c.case_id, "entry": c.entry, "operation_limit": c.limit,
                       "deadline_mode": c.deadline_mode, "expected_type": c.expected_type,
                       "expected_code": c.expected_code, "expected_attempts": c.attempts,
                       "expected_completed": c.completed, "synthetic_bridge": c.synthetic_bridge}
                      for c in cases],
            "source_manifest": source_record["manifest"],
            "adapter_inputs": "SYNTHETIC_NOMINAL_BRIDGES_NOT_ACTUAL_QUANTIZER_OUTPUTS",
            "original_quantizer_calls_permitted": 0, "directional_moments_calls_permitted": 0,
        }
        originals.write("FIXTURE_DECLARATION.json", declaration)
        for index, case in enumerate(cases):
            clock.check()
            rows.append(one(case, index, originals, failure, clock))
    except BaseException as error:
        failure.remember("candidate-collection", error)
    finally:
        failure.attempt("entry-observer-close", guard.close)
    if failure.primary is not None:
        failure.attempt("collection-failure-cleanup-clock", clock.start_cleanup)
        failure.attempt("partial-candidate-summary", lambda: originals.write("CANDIDATE_SUMMARY.json", {
            "schema": "floor35.candidate-summary.v1", "complete": False, "cases": rows,
            "observed_entries": guard.record(), "failure": failure.record(),
            "candidate_retried": False, "execution_authority": "DENY_ALL",
        }))
    failure.raise_first()
    entries = guard.record()
    if entries != {"floor": 28, "adapter": 7, "old_quantizer": 0, "old_directional": 0}:
        raise AssertionError("observed actual entry budget")
    totals = {
        "attempts": sum(row["work_attempts"] or 0 for row in rows),
        "completed": sum(row["work_completed"] or 0 for row in rows),
    }
    if (len(rows) != COUNT or sum(row["kind"] == "returned" for row in rows) != len(POSITIVE_IDS)
            or totals != {"attempts": EXPECTED_ATTEMPTS, "completed": EXPECTED_COMPLETED}):
        raise AssertionError("fixed completed candidate accounting")
    if checker_loaded():
        raise RuntimeError("early independent checker import")
    candidate_summary = {
        "schema": "floor35.candidate-summary.v1", "complete": True, "cases": rows,
        "candidate_count": COUNT, "returned": 12, "refused": 23, "work": totals,
        "observed_entries": entries, "source_bound_modules": modules(root, source_record, failure, clock),
        "physical_calibration": None, "full_host_cost": None, "execution_authority": "DENY_ALL",
    }
    originals.write("CANDIDATE_SUMMARY.json", candidate_summary)
    inventory = originals.inventory()
    if tuple(row["path"] for row in inventory) != PRESEAL_FILES or len(inventory) != 201:
        raise AssertionError("all candidate originals must exist before seal")
    records = originals.seal(PRESEAL_FILES)
    seal = {
        "schema": "floor35.candidate-seal.v1", "candidate_count": COUNT, "candidate_entries": entries,
        "files": records, "sealed_ns": monotonic_ns(), "reference_imported_before_seal": False,
    }
    originals.write("CANDIDATE_SEAL.json", seal)
    seal_bytes = originals.read("CANDIDATE_SEAL.json")
    originals.sealed.add("CANDIDATE_SEAL.json")
    for row in records:
        if identity(originals.read(row["path"])) != {"bytes": row["bytes"], "sha256": row["sha256"]}:
            raise AssertionError("candidate bytes changed at import boundary")
    if checker_loaded():
        raise RuntimeError("checker appeared before declared import")
    clock.check()
    checker = importlib.import_module("affine_floor_qualification_v1.q_checker")
    imported_ns = monotonic_ns()
    imported = {
        "schema": "floor35.checker-import.v1", "imported_ns": imported_ns,
        "candidate_seal": identity(seal_bytes), "reference_imported_before_seal": False,
        "source_bound_modules": modules(root, source_record, failure, clock),
    }
    originals.write("CHECKER_IMPORT.json", imported)
    checked = checker.run(originals, failure, clock)
    return {"candidate": candidate_summary, "independent": checked,
            "candidate_seal": identity(seal_bytes), "observed_entries": entries}
