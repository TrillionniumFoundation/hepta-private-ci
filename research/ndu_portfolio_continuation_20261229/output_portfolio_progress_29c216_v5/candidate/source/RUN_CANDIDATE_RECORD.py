"""Bounded, create-only saved-candidate enclosure/improvement record."""
import argparse
from pathlib import Path
import ce_exact as E
from ce_runtime import dispatch, encoded, pin, read_file
from ce_origin import Originals
from ce_extract import extract
from ce_bounds import calculate


def body(runtime):
    E.COUNTS["operations"] = 0
    E.GUARD = runtime.clock.work
    runtime.clock.work_phase = "admit_exact_saved_parents"
    runtime.clock.work()
    originals = Originals(runtime, runtime.binding)
    parent_bindings = originals.admit()
    runtime.clock.work_phase = "extract_complete_registered_enclosures"
    evidence = extract(originals, parent_bindings)
    runtime.emit("ADMITTED_EVIDENCE.json", encoded(evidence))
    runtime.clock.work_phase = "saved_interval_certificates_and_selection"
    runtime.clock.work()
    result = calculate(evidence)
    runtime.emit("CANDIDATE_ENCLOSURES.json", encoded(result))
    for index, row in enumerate(result["all_12_candidates"], 1):
        runtime.clock.work()
        runtime.emit("CANDIDATE_%02d.json" % index, encoded(row))
    runtime.emit("SELECTION_RECORD.json", encoded(result["selection"]))
    runtime.emit("FORWARD_HANDOFF.json", encoded({
        "schema": "ndu.q4.candidate-next-forward-interface.v1",
        "selection_record": runtime.written["SELECTION_RECORD.json"],
        "selection_status": result["selection"]["status"],
        "selected_id": result["selection"]["selected_id"],
        "theta_before": result["selection"]["theta_before"],
        "theta_candidate": result["selection"]["theta_after"],
        "parameter_encoding": "three reduced exact Fraction string pairs",
        "primitive_entry": "physical_model.build_graph(tuple[Fraction,3])",
        "primitive_source_sha256": "2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb",
        "primitive_manifest_sha256": "3d477e16ae8261a53f49a5b3281acbce60d112ad261742ab3c7a738ce25a0fc8",
        "fixed_input_sha256": result["input_sha256"],
        "certified_source_operator": {"h": ["1", "4"], "beta": ["1", "2"],
                                      "gamma": ["4", "5"], "fixed_external_mu": [["1", "2"], ["1", "2"]]},
        "priority_next_profile": "separately_frozen_utility_clock_gamma_one_with_explicit_time_cost",
        "operator_change_requires_new_baseline_and_candidate": True,
        "old_value_enclosures_reusable_under_changed_operator": False,
        "future_source_manifest": None, "fresh_baseline_actual": None,
        "fresh_candidate_actual": None, "applied_parameter_owner": None,
        "execution_authorized": False, "new_forward_executed": False
    }))
    # No new mathematical evaluation after this point. Closing only rereads bytes.
    runtime.clock.begin_close()
    runtime.clock.work_phase = "close_originals"
    stability = originals.recheck()
    binding_raw, binding_token = read_file(runtime.binding_path, 65536)
    E.equal(pin(binding_raw), runtime.binding_pin, "binding.after_pin")
    E.equal(binding_token, runtime.binding_token, "binding.after_identity")
    runtime.emit("INPUT_STABILITY.json", encoded(stability))
    return {
        "schema": "ndu.q4.candidate-process-result.v1", "passed": True,
        "meaning": "Complete saved-arithmetic candidate record; no new forward and no parameter adoption",
        "selection_status": result["selection"]["status"],
        "selected_id": result["selection"]["selected_id"],
        "theta_before": result["selection"]["theta_before"],
        "theta_after": result["selection"]["theta_after"],
        "strict_gain_lower": result["selection"]["strict_gain_lower"],
        "complete_points": 13, "complete_candidates": 12, "complete_segments": 6,
        "enabled_certificates": result["enabled_certificates"],
        "evidence": runtime.written["ADMITTED_EVIDENCE.json"],
        "candidate_enclosures": runtime.written["CANDIDATE_ENCLOSURES.json"],
        "selection_record": runtime.written["SELECTION_RECORD.json"],
        "forward_handoff": runtime.written["FORWARD_HANDOFF.json"],
        "input_stability": runtime.written["INPUT_STABILITY.json"],
        "new_forward_calls": 0, "new_sqrt_calls": 0, "new_parent_verifier_calls": 0,
        "applied_parameter_updates": 0, "arithmetic_operations": E.COUNTS["operations"],
        "actual_root_admission": None
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--review", required=True)
    parser.add_argument("--review-sha", required=True)
    args = parser.parse_args()
    return dispatch("candidate_record", args, body)


if __name__ == "__main__":
    raise SystemExit(main())

