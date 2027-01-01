"""Exactly22 candidate calls, immutable seal, then exactly8 independent references."""

import importlib
import sys
from time import monotonic_ns

from .admission import origins
from .capture import capture_case
from .fixtures import CASE_IDS, POSITIVE_IDS
from .reference_calls import call_reference
from .support import decoded

FORBIDDEN = ("approximate_inner_gap_qualification_v1.checks",
             "approximate_inner_gap_qualification_v1.reference")


def require(condition, name):
    if not condition:
        raise ValueError(name)


def run(root, store, phase, source, state):
    require(not any(name in sys.modules for name in FORBIDDEN), "REFERENCE_PRELOADED")
    def event(kind, case=None, details=None):
        index = state["events"]
        store.json(f"events/{index:03d}.json", {
            "ordinal": index, "kind": kind, "case": case,
            "monotonic_ns": monotonic_ns(), "details": details})
        state["events"] += 1
    initial_origins = origins(root, source)
    for case in CASE_IDS:
        phase.check()
        capture_case(case, store, phase, state, event)
    require([r["case"] for r in state["cases"]] == list(CASE_IDS), "EXACT_CASE_ORDER")
    candidate_totals = {key: sum(r[key] for r in state["cases"]) for key in
                        ("public_attempts", "public_returns", "attempts", "completed",
                         "checkpoint_attempts", "checkpoint_completed")}
    require(candidate_totals == {"public_attempts": 22, "public_returns": 8,
                                "attempts": 829, "completed": 824,
                                "checkpoint_attempts": 1683, "checkpoint_completed": 1681}, "CANDIDATE_TOTALS")
    require(state["dispatch_attempts"] == 22 and state["fixture_attempts"] == 22
            and state["fixture_returns"] == 22 and state["events"] == 44, "NO_EXTRA_CALLS")
    require(not any(name in sys.modules for name in FORBIDDEN), "REFERENCE_BEFORE_SEAL")
    sealed = dict(store.identities)
    require(len(sealed) == 119, "PRESEAL119")
    for name in sealed:
        store.read(name)
    store.json("CANDIDATE_SEAL.json", {
        "schema": "approximate-inner-gap22.seal.v1", "candidate_count": 22,
        "candidate_totals": candidate_totals, "case_order": list(CASE_IDS),
        "reference_imported": False, "files": sealed, "source": source,
        "module_origins": initial_origins, "immutable_after_seal": True})
    event("candidates_sealed")
    require(not any(name in sys.modules for name in FORBIDDEN), "REFERENCE_IMPORT_ORDER")
    check_module = importlib.import_module(FORBIDDEN[0])
    oracle_module = importlib.import_module(FORBIDDEN[1])
    phase.check()
    module_view = origins(root, source)
    require(all(name in module_view for name in FORBIDDEN), "REFERENCE_ORIGINS")
    store.json("REFERENCE_MODULE.json", {"module_origins": module_view,
        "candidate_seal": store.identities["CANDIDATE_SEAL.json"],
        "all22_complete_before_import": True})
    for case in CASE_IDS:
        phase.check()
        prefix = f"cases/{case}/"
        captured = decoded(store.read(prefix + "INPUT.json"))
        work = decoded(store.read(prefix + "WORK.json"))
        outcome = decoded(store.read(prefix + "OUTCOME.json"))
        checked = check_module.inspect_case(case, captured, work, outcome)
        if case in POSITIVE_IDS:
            returned = decoded(store.read(prefix + "RETURNED.json"))
            require(returned == work["provisional_result"]
                    and outcome["returned_matches_provisional"] is True, "RETURNED_ORIGINAL")
        checked["input"] = store.identities[prefix + "INPUT.json"]
        checked["work"] = store.identities[prefix + "WORK.json"]
        checked["outcome"] = store.identities[prefix + "OUTCOME.json"]
        store.json(prefix + "CHECK.json", checked)
        state["case_checks"].append({"case": case, "checks": checked["checks"], "passed": True})
    for case in POSITIVE_IDS:
        phase.check()
        prefix = f"cases/{case}/"
        captured = decoded(store.read(prefix + "INPUT.json"))
        work = decoded(store.read(prefix + "WORK.json"))
        data = check_module.reference_input(captured)
        result = call_reference(case, data, oracle_module.reference, store, phase, state, event)
        checked = check_module.compare_reference(work, result)
        checked["reference"] = store.identities[prefix + "REFERENCE.json"]
        checked["candidate_work"] = store.identities[prefix + "WORK.json"]
        store.json(prefix + "REFERENCE_CHECK.json", checked)
        state["reference_checks"].append({"case": case, "checks": checked["checks"], "passed": True})
        event("reference_exit", case, {"steps": result["steps"], "passed": True})
    require(state["reference_attempts"] == state["reference_returns"] == 8, "REFERENCE8")
    require(sum(x["steps"] for x in state["references"]) == 2340, "REFERENCE_STEPS2340")
    for name, expected in sealed.items():
        require(store.identities[name] == expected, "SEAL_ENTRY_CHANGED")
        store.read(name)
    event("scientific_checks_complete")
    require(state["events"] == 62, "EVENT62")
    phase.check()
    result = {"schema": "approximate-inner-gap22.qualification.v1",
        "scientific_checks_passed": True, "case_order": list(CASE_IDS),
        "candidate_totals": candidate_totals, "candidate_dispatch_attempts": 22,
        "fixture_attempts": state["fixture_attempts"], "fixture_returns": state["fixture_returns"],
        "reference_attempts": state["reference_attempts"], "reference_returns": state["reference_returns"],
        "reference_steps": 2340, "case_checks": state["case_checks"],
        "reference_checks": state["reference_checks"], "references": state["references"],
        "candidate_seal": store.identities["CANDIDATE_SEAL.json"], "events": 62,
        "execution_permission": "DENY_ALL", "physical_cost": None,
        "calibration_coverage": None, "physical_model_feasibility": None,
        "scope": "FIXED_SYNTHETIC_ARITHMETIC_ONLY", "finite_differences": 0,
        "roots": 0, "models": 0, "complete_transport_result": False,
        "final_zero_exit_and_complete_retention_required": True}
    store.json("QUALIFICATION.json", result)
    phase.check()
    return result
