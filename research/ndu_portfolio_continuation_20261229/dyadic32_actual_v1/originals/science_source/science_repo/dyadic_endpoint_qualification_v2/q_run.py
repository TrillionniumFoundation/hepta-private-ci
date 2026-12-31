"""Seal all candidates before independent decoding and original backend validation."""
import hashlib
import importlib
from .q_admission import checker_absent, module_bindings
from .q_contract import CASE_IDS, POSITIVE_IDS, REJECTION_CODES
from .q_io import identity, read_bytes, require
from .q_inputs import load_fixture, build_cases, freeze_inputs, verify_inputs
from .q_calls import call_one


def selected_rows(writer, prefixes):
    return [r for r in writer.inventory() if r["path"].startswith(prefixes)]


def verify_seal(writer, seal, checkpoint):
    for row in seal["members"]:
        checkpoint()
        require(identity(writer.root / row["path"]) == {k: row[k] for k in ("bytes", "sha256")},
                "SEALED_ORIGINAL_CHANGED:" + row["path"])
    names = {row["path"] for row in seal["members"]}
    actual = {row["path"] for row in selected_rows(writer, ("inputs/", "candidate/"))}
    require(actual == names, "SEALED_ORIGINAL_SET_CHANGED")


def run(root, freeze, writer, checkpoint):
    checkpoint()
    fixture = load_fixture(root)
    modules_before = module_bindings(root, freeze, False)
    writer.write("MODULE_BEFORE.json", {
        "files": modules_before, "own_checker_absent": checker_absent(),
        "backend_module_definition_load_is_not_validate_call": True,
        "backend_validate_calls": 0, "directional_moments_calls": 0})
    cases = build_cases(fixture)
    input_pins = freeze_inputs(cases, writer, checkpoint)
    values, candidate_rows = {}, []
    for number, case in enumerate(cases):
        checkpoint()
        require(checker_absent(), "EARLY_CHECKER_IMPORT")
        writer.event({"phase": "candidate.begin", "case": case["case_id"], "ordinal": number + 1})
        value, row = call_one(case, writer, checkpoint)
        candidate_rows.append(row)
        if value is not None:
            values[case["case_id"]] = value
        writer.event({"phase": "candidate.complete", "case": case["case_id"], "ordinal": number + 1})
    require(tuple(row["case_id"] for row in candidate_rows) == CASE_IDS, "CANDIDATE_CASE_ORDER")
    require(tuple(values) == POSITIVE_IDS, "POSITIVE_RETURN_SET")
    require(tuple((r["case_id"], r["error"]["code"]) for r in candidate_rows
                  if r["status"] == "EXPECTED_REFUSAL") == REJECTION_CODES, "EXPECTED_REFUSAL_SET")
    verify_inputs(cases, input_pins, writer, checkpoint)
    require(module_bindings(root, freeze, False) == modules_before and checker_absent(),
            "CANDIDATE_MODULE_MUTATION")
    events = read_bytes(writer.root / "CALL_EVENTS.jsonl")
    seal = {"schema": "hepta.dyadic-qualification.candidate-seal.v2",
            "candidate_calls": 24, "backend_validate_calls": 0, "directional_moments_calls": 0,
            "positive_returns": 8, "expected_refusals": 16,
            "members": selected_rows(writer, ("inputs/", "candidate/")),
            "event_prefix": {"bytes": len(events), "sha256": hashlib.sha256(events).hexdigest()},
            "backend_definitions_loaded_before_seal": True, "own_checker_absent": True}
    seal_pin = writer.write("CANDIDATE_SEAL.json", seal)
    verify_seal(writer, seal, checkpoint)
    checkpoint()
    writer.event({"phase": "checker.import.begin", "candidate_seal": seal_pin})
    checker = importlib.import_module(".q_checker", __package__)
    module_bindings(root, freeze, True)
    writer.event({"phase": "checker.import.complete", "candidate_seal": seal_pin})
    result = checker.check_all(root, cases, values, candidate_rows, input_pins, writer, checkpoint)
    require(result["backend_validate_calls"] == 8 and result["directional_moments_calls"] == 0,
            "POSTSEAL_CALL_COUNTS")
    verify_seal(writer, seal, checkpoint)
    after = module_bindings(root, freeze, True)
    earlier = {row["module"]: row for row in modules_before}
    later = {row["module"]: row for row in after}
    require(all(later[name] == row for name, row in earlier.items()), "POSTSEAL_MODULE_MUTATION")
    writer.write("MODULE_AFTER.json", {
        "files": after, "earlier_modules_unchanged": True,
        "backend_validate_calls": 8, "directional_moments_calls": 0})
    postseal = writer.write("POSTSEAL_SEAL.json", {
        "schema": "hepta.dyadic-qualification.postseal-seal.v2",
        "candidate_seal": seal_pin, "members": selected_rows(writer, ("postseal/",)),
        "backend_validate_calls": 8, "work_finish_calls": 8, "directional_moments_calls": 0})
    checkpoint()
    summary = {"schema": "hepta.dyadic-qualification.actual.v2",
               "status": "PASSED_FIXED_24_PLUS_8", "scientific_passed": True,
               "candidate_calls": 24, "positive_returns": 8, "expected_refusals": 16,
               "backend_validate_calls": 8, "work_finish_calls": 8,
               "directional_moments_calls": 0, "candidate_seal": seal_pin,
               "postseal_seal": postseal, "cases": [
                   {"case_id": row["case_id"], "status": row["status"],
                    "error_code": row.get("error", {}).get("code"),
                    "record": {"path": "candidate/" + row["case_id"] + ".json",
                               **identity(writer.root / ("candidate/" + row["case_id"] + ".json"))}}
                   for row in candidate_rows], "independent_checks": result,
               "upstream_validation_status": "DENY_ALL", "q_floor_verified": False,
               "rust_joint_count_law_qualified": False, "physical_cost": None,
               "calibration_error": None, "host_total_cost": None,
               "final_acceptance_requires_exit_zero": True}
    writer.write("QUALIFICATION.json", summary)
    checkpoint()
    return summary
