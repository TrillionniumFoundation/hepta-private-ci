"""Candidate phase, immutable seal, then independent read-only relation checks."""
import importlib
import sys
import time
from .q_admission import checker_absent, module_bindings, source_snapshot
from .q_calls import call_one
from .q_contract import CASE_IDS, PACKAGE
from .q_inputs import freeze_inputs, load_cases, verify_inputs
from .q_io import encoded, identity, pin_bytes, require


def run(root, freeze, source_before, writer, checkpoint, live):
    require(checker_absent(), "READER_PRESENT_BEFORE_CANDIDATES")
    api, cases = load_cases(root, checkpoint, live)
    require(live["fixture_factory_calls"] == live["fixture_factory_completed"] == 2,
            "FIXTURE_FACTORY_ACTUAL_COUNTS")
    originals = freeze_inputs(cases, api, writer, checkpoint, live)
    before_modules = module_bindings(root, freeze, False)
    writer.write("MODULES_BEFORE.json", {"modules": before_modules, "reader_loaded": False})
    rows = []
    for cid, case in zip(CASE_IDS, cases):
        checkpoint()
        rows.append(call_one(cid, case, api, originals[cid], writer, checkpoint, live))
    unchanged = verify_inputs(cases, api, originals, checkpoint, live)
    after_source = source_snapshot(root, freeze, checkpoint)
    writer.write("CANDIDATE_SOURCE_AFTER.json", {"files": after_source,
                 "unchanged": after_source == source_before})
    require(after_source == source_before, "CANDIDATE_PHASE_SOURCE_CHANGED")
    modules = module_bindings(root, freeze, False)
    require(modules == before_modules, "CANDIDATE_PHASE_MODULE_CHANGED")
    writer.write("MODULES_AFTER_CANDIDATES.json", {"modules": modules, "reader_loaded": False})
    require(live["attempted_calls"] == 32 and live["returned_calls"] == 10
            and live["exception_calls"] == 22 and live["completed_cases"] == list(CASE_IDS),
            "CANDIDATE_FIXED_COMPLETION")
    require(live["input_snapshot_calls"] == live["input_snapshot_completed"] == 96,
            "INPUT_SNAPSHOT_ACTUAL_COUNTS")
    require(checker_absent(), "READER_IMPORTED_BEFORE_SEAL")
    members = [row for row in writer.inventory() if row["path"].startswith("cases/")]
    seal = {"schema": "hepta.f64-residual-qualification.candidate-seal.v1",
            "members": members, "input_after": unchanged, "case_order": list(CASE_IDS),
            "attempted_calls": 32, "returned_calls": 10, "exception_calls": 22,
            "fixture_factory_calls": 2, "reader_loaded": False,
            "monotonic_ns": time.monotonic_ns(), "source_freeze": identity(root / "SOURCE_FREEZE_V1.json"),
            "source_before_after_exact": True, "module_before_after_exact": True}
    seal_pin = writer.write("CANDIDATE_SEAL.json", seal)
    require(identity(writer.root / "CANDIDATE_SEAL.json") ==
            {k: seal_pin[k] for k in ("bytes", "sha256")}, "CANDIDATE_SEAL_READBACK")
    checkpoint()
    reader_import_ns = time.monotonic_ns()
    reader = importlib.import_module(PACKAGE + ".q_reader")
    checkpoint()
    live["reader_progress"] = {}
    report = reader.read_all(writer.root, seal_pin, checkpoint, live["reader_progress"])
    report["reader_import_monotonic_ns"] = reader_import_ns
    require(reader_import_ns >= seal["monotonic_ns"], "SEAL_ORACLE_ORDER")
    require(report["passed"] is True and report["candidate_reinvocations"] == 0,
            "INDEPENDENT_READER_FAILED")
    writer.write("READER_REPORT.json", report)
    after_modules = module_bindings(root, freeze, True)
    writer.write("MODULES_AFTER_READER.json", {"modules": after_modules,
        "prior_modules_exact": all(row in after_modules for row in before_modules)})
    require(all(row in after_modules for row in before_modules), "READER_CHANGED_PRIOR_MODULE")
    checkpoint()
    require(source_snapshot(root, freeze, checkpoint) == source_before, "READER_CHANGED_SOURCE")
    require(identity(writer.root / "CANDIDATE_SEAL.json") ==
            {k: seal_pin[k] for k in ("bytes", "sha256")}, "READER_CHANGED_SEAL")
    for member in members:
        checkpoint()
        require(identity(writer.root / member["path"]) ==
                {k: member[k] for k in ("bytes", "sha256")}, "READER_CHANGED_CANDIDATE")
    summary = {"schema": "hepta.f64-residual-qualification.result.v1",
        "status": "PASSED_FIXED_QUALIFICATION", "scientific_passed": True,
        "candidate_calls": 32, "positive_returns": 10, "expected_refusals": 22,
        "fixture_factory_calls": 2, "typed_input_snapshots": 96,
        "actual_attempts": report["actual_candidate_attempts"],
        "reader_work": report["reader_work"], "sealed_candidate": seal_pin,
        "reader_report": identity(writer.root / "READER_REPORT.json"),
        "scope": "synthetic supplied F64-word real problems only",
        "P10_anchor": "coarse sign/scale; not high-precision independent oracle",
        "native_origin": None, "physical_cost": None, "model_error": None,
        "probability_projection_error": None, "execution_authority": "DENY_ALL",
        "extra_root_solver_calls": 0, "native_calls": 0, "neural_calls": 0,
        "candidate_retries": 0, "candidate_kernel_used_by_reader": False}
    writer.write("QUALIFICATION.json", summary)
    return summary
