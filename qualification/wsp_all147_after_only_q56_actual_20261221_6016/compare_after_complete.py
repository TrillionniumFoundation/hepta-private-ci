"""Parent-only comparison to the one existing Q56 inverse result.

The complete all147 computation and ending guards must finish first. The old
reference is absent from the worker's inputs, read allowlist and source modules.
No full147 independent inverse run exists or is claimed by this comparator.
"""
import json
from saved_reference_reader import bind_saved_reference


def need(value, message):
    if not value:
        raise ValueError(message)


def compare_after_complete(protocol, spec, outputs, checked):
    need(set(outputs) == {"worker", "entry", "compiled", "admission", "geometry", "collection", "source"},
         "exact current result roles from the completed parent collection")
    current = {role: json.loads(checked(pin)) for role, pin in outputs.items()}
    worker, entry, compiled, admission, geometry = (current[k] for k in
        ("worker", "entry", "compiled", "admission", "geometry"))
    collection, source = current["collection"], current["source"]
    key = "wsp601614-old33-all147-shared-preimages-20261221-v1"
    need(worker["scientific_key"] == entry["scientific_key"] == admission["scientific_key"] == key,
         "one new completed all147 computation")
    need(worker["worker_passed"] is True and worker["complete_mathematical_compilation"] is True
         and worker["completed_state_records"] == 319 and worker["failures"] == []
         and worker["ending_source_readback"] is True and
         worker["ending_input_reference_and_numeric_profile_readback"] is True and
         entry["overall_entry_passed"] is True and entry["worker_returned"] is True and
         entry["errors"] == [] and entry["denials"] == [],
         "no saved inverse read until complete new computation and ending gates")
    need(collection["scientific_key"] == source["scientific_key"] == key and
         collection["entry_passed_before_collection"] is True and
         collection["collection_completed"] is True and
         collection["post_collection_source_runtime_resource_and_no_denial_guards"] is True and
         collection["all_denials_including_collection"] == [] and
         collection["collection_error"] is None and source["scientific_completed"] is True and
         source["entry_returned"] is True and source["entry_exit_code"] == 0 and
         source["protocol_sha256"] == entry["protocol_sha256"] and
         source["all_transport_bytes_unchanged_after"] is True and source["errors"] == [],
         "same completed source and actual post-collection guards")
    need(compiled["status"] == "CONDITIONAL_MATHEMATICAL_CORE_COMPLETE" and
         len(compiled["all147_families"]) == len(geometry["families"]) == 147,
         "full new147 result and complete original geometry")
    selected = compiled["all147_families"][56]
    family = geometry["families"][56]
    need(selected["coordinate"] == family["coordinate"] == 56 and
         selected["status"] == "ALL319_CONDITIONAL_CONSTRAINTS_COMPLETED" and
         family["previous_geometric_empty"] is False and
         family["original_rank_interval"] == [1134692051, 1134696389],
         "fixed original4339-word comparison subfamily")
    lineage = admission["source_numbers"]["family_binding"]
    need(lineage["family_geometric_baseline_sha256"] == geometry["parent_sha256"] ==
         "563ac58c18ffc34e9f5914ec3ad02fa324622e734f8fb55efc266d69ed748a86" and
         lineage["current_reference_checkpoint_sha256"] ==
         "e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4" and
         lineage["all_noncoordinate_typed_fields_and_number_lexemes_equal"] is True,
         "old e6 and new563a define the same coordinate56 family, not other coordinates")
    # Metadata view for the unchanged original reader. It is never a science
    # request and does not manufacture an old worker or native terminal result.
    old = json.loads(checked(protocol["references"]["legacy_provenance_protocol"]))
    original49 = old["original49_roles"]
    view = {"case_id": "old33_08_train_07", "world_states": 319, "coordinate": 56,
            "rank_lower": 1134692051, "rank_upper": 1134696389,
            "inputs": {role: protocol["inputs"][role] for role in original49}}
    bound = bind_saved_reference(spec, view, checked)
    comparisons, count = {}, 0
    for name, old_name in (("inner", "inner403_interval"), ("outer", "outer406_interval")):
        new_interval, old_interval = selected[name]["interval"], bound[old_name]
        comparisons[name + "_empty_status_equal"] = (new_interval is None) == (old_interval is None)
        if new_interval is not None and old_interval is not None:
            need(type(new_interval) is list and len(new_interval) == 2 and
                 all(type(v) is int for v in new_interval), "current complete integer interval")
            comparisons[name + "_lower_equal"] = new_interval[0] == old_interval[0]
            comparisons[name + "_upper_equal"] = new_interval[1] == old_interval[1]
            count += 2
    need(count <= 4, "at most four post-completion numeric boundary relations")
    return {"schema": "hepta.shared147.after-only-q56-independent-local-comparison.v2",
        "new_computation_completed_before_reference_read": True,
        "full147_independent_old_inverse_exists_or_is_claimed": False,
        "original147_geometric_domains_are_not_a_policy_inverse_gold": True,
        "subfamily": 56, "relations": comparisons, "all_relations_true": all(comparisons.values()),
        "integer_boundary_relations": count, "integer_boundary_relation_limit": 4,
        "reference": bound, "new_native_or_head_or_inverse_or_DP_calls": 0,
        "comparison_disagreement_changes_prior_results_or_selects_another_point": False,
        "actual_local_parent_terminal_and_artifact_origin_must_be_verified_by_the_calling_caller": True,
        "normal_provider_attestation_claimed": False,
        "original_cloud_unknown_reclassified": False,
        "this_function_does_not_manufacture_a_provider_attestation": True,
        "algorithm_completion_and_comparison_agreement_are_separate_fields": True}
