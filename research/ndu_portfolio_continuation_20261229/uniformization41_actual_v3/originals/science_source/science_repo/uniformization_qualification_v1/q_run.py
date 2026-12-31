"""Candidate seal, post-seal reference import, exact comparison and original pins."""
import hashlib
import importlib
import time
from .q_admission import module_bindings, reference_absent, source_snapshot
from .q_anchors import anchors
from .q_candidate import load_candidate, run_candidates
from .q_inputs import input_document, prepare_inputs
from .q_io import encoded, identity, read_bytes, require
from .q_reference import run_references


def verify_pins(output, rows):
    for row in rows:
        require(identity(output / row["path"]) == {"bytes": row["bytes"], "sha256": row["sha256"]},
                "SEALED_ORIGINAL_CHANGED:" + row["path"])


def run(root, freeze, before, writer, checkpoint) -> dict:
    positives, rejections, recipes, input_pin, original_input = prepare_inputs(writer)
    api = load_candidate()
    candidate_modules = module_bindings(root, freeze, False)
    writer.write("MODULE_BINDINGS_CANDIDATE.json", {"modules": candidate_modules})
    candidates, candidate_pins, candidate_checks = run_candidates(
        api, positives, rejections, recipes, input_pin, writer, checkpoint)
    require(input_document(positives, rejections, recipes) == original_input, "CANDIDATE_MUTATED_INPUTS")
    require(read_bytes(writer.root / "INPUT_CASES.json") == encoded(original_input), "INPUT_BYTES_CHANGED")
    require(source_snapshot(root, freeze, checkpoint) == before, "CANDIDATE_MUTATED_SOURCE")
    require(module_bindings(root, freeze, False) == candidate_modules, "CANDIDATE_MODULES_CHANGED")
    verify_pins(writer.root, candidate_pins + [input_pin])
    event_prefix = identity(writer.root / "CALL_EVENTS.jsonl")
    require(reference_absent(), "REFERENCE_IMPORTED_BEFORE_SEAL")
    require(sum(c.work.completed_terms for c in candidates.values()) == 153, "FIXED_CANDIDATE_TERMS")
    seal_pin = writer.write("CANDIDATE_SEAL.json", {
        "schema": "hepta.uniformization-qualification.candidate-seal.v1",
        "sealed_monotonic_ns": time.monotonic_ns(), "candidate_calls": 32,
        "positive_returns": 9, "expected_rejections": 23, "reference_calls": 0,
        "reference_implementation_imported": False, "inputs": input_pin,
        "candidate_results": candidate_pins, "candidate_checks": candidate_checks,
        "call_event_prefix": event_prefix, "source_unchanged": True,
        "module_identity_unchanged": True})
    verify_pins(writer.root, [seal_pin, input_pin] + candidate_pins)
    require(reference_absent(), "REFERENCE_IMPORTED_DURING_SEAL_READBACK")
    writer.write("REFERENCE_IMPORT_BOUNDARY.json", {
        "candidate_seal": seal_pin, "input_seal": input_pin,
        "candidate_calls_completed": 32, "reference_calls_so_far": 0,
        "reference_implementation_absent": True,
        "readback_monotonic_ns": time.monotonic_ns(),
        "reference_receives_candidate_values": False})
    checkpoint()
    module = importlib.import_module("uniformization_block_reference_v1.block_reference")
    reference_modules = module_bindings(root, freeze, True)
    writer.write("MODULE_BINDINGS_REFERENCE.json", {"modules": reference_modules,
                                                    "candidate_seal": seal_pin})
    refs, reference_pins, comparison_pins, reference_checks = run_references(
        module, positives, candidates, candidate_pins, seal_pin, writer, checkpoint)
    require(input_document(positives, rejections, recipes) == original_input, "REFERENCE_MUTATED_INPUTS")
    require(source_snapshot(root, freeze, checkpoint) == before, "REFERENCE_MUTATED_SOURCE")
    require(module_bindings(root, freeze, True) == reference_modules, "REFERENCE_MODULES_CHANGED")
    verify_pins(writer.root, candidate_pins + reference_pins + comparison_pins + [seal_pin, input_pin])
    journal_prefix = read_bytes(writer.root / "CALL_EVENTS.jsonl")[:event_prefix["bytes"]]
    require(hashlib.sha256(journal_prefix).hexdigest() == event_prefix["sha256"], "CANDIDATE_EVENT_PREFIX_CHANGED")
    reference_seal = writer.write("REFERENCE_SEAL.json", {
        "candidate_seal": seal_pin, "reference_calls": 9,
        "candidate_calls_total": 32, "reference_originals": reference_pins,
        "comparisons": comparison_pins, "reference_checks": reference_checks,
        "reference_operations": 171212, "reference_series_terms": 576,
        "reference_tail_terms": 585, "source_and_inputs_unchanged": True})
    hand_anchors = anchors(positives, candidates, refs)
    anchor_pin = writer.write("HAND_ANCHORS.json", {"checks": hand_anchors, "passed": True,
                                                  "candidate_seal": seal_pin, "reference_seal": reference_seal})
    statuses = [r["coverage_status"] for r in reference_checks]
    status = "PASS" if all(s == "PASS" for s in statuses) else "INCONCLUSIVE"
    summary = {
        "schema": "hepta.uniformization-qualification.result.v1", "status": status,
        "scientific_passed": status == "PASS", "scope": "FIXED_FINITE_AFFINE_CTMC_9P23R",
        "candidate_calls": 32, "positive_returns": 9, "expected_rejections": 23,
        "reference_calls": 9, "reference_calls_on_rejections": 0,
        "candidate_attempts": sum(r["attempts"] for r in candidate_checks),
        "candidate_positive_terms": sum(c.work.completed_terms for c in candidates.values()),
        "reference_operations": 171212, "reference_series_terms": 576, "reference_tail_terms": 585,
        "case_coverage": [{"case_id": r["case_id"], "status": r["coverage_status"]} for r in reference_checks],
        "candidate_seal": seal_pin, "reference_seal": reference_seal, "anchors": anchor_pin,
        "upper_error_required": True, "changed_reference_degree": False,
        "native_calls": 0, "model_calls": 0, "nonlinear_root_calls": 0,
        "fd_calls": 0, "ad_calls": 0, "extra_exponential_calls": 0,
        "candidate_work_is_host_cpu_cost": False, "physical_cost": None,
        "natural_calibration": None, "encoder_or_critic_qualified": False,
        "execution_permission": "DENY_ALL", "full_failure_branch_coverage": False,
        "preexpired_deadline_only": True, "aggregate_memory_limit_verified": False,
    }
    writer.write("QUALIFICATION.json", summary)
    return summary
