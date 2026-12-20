"""Prepared next-profile physical caller; not called by any frozen runner.
Targets are accepted only after the full generated tree exists.
"""
import neural_media_tree_promise as T
from promise_event_adapter import EpisodePolicyAdapter, PUBLIC_FIELDS, PRIVATE_FIELDS_NEVER_PUBLIC
from promise_event_compiler import Catalog, need, pinned, identity


def build_with_promises(model, embedding, mask, plan_raw, domain, catalog, source_result,
                        shared_reference, shared_counts, *, probability_mode, all_A_catalog=None):
    need(type(catalog) is Catalog, "compiled_saved_catalog_before_forward")
    adapter = EpisodePolicyAdapter(plan_raw, domain, catalog, "complete_column_enumeration",
                                   probability_mode, all_A_catalog)
    return T.build_tree_episode_column(model, embedding, mask, adapter, source_result,
                                       shared_reference, shared_counts)


def score_and_compare_after_generation(tree, targets, catalog, original_raw, original_pin):
    need(type(catalog) is Catalog, "same_catalog")
    family_key = tree["controller"]["domain"], tree["controller"]["policy_root_key_hex"]
    family = catalog.families[family_key]
    need(tuple(sorted(identity(original_raw).items())) in family.saved_column_bindings,
         "exact_compiled_column_reference")
    original = pinned(original_raw, original_pin, 4 << 20)["tree"]
    need(tree["controller"]["private_column_id"] == original["controller"]["private_column_id"],
         "same_persistent_column")
    T.evaluate_tree(tree, targets)
    record = T.episode_column_tree_record(tree)
    for key in ("payloads", "policy_nodes", "leaves", "first_branches", "encoder_memory",
                "initial_public_sha256", "root_mask_f32_hex", "integer_total",
                "failure_probability_count"):
        need(record[key] == original[key], "actual_physical_postimage:" + key)
    for key in ("decision_edges", "physical_edges", "terminal_leaf_links"):
        need(record["event_graph"][key] == original["event_graph"][key], "same_physical_edges:" + key)
    fields = ("kind", "before_phase", "phase", "remaining_refines", "pending_action",
              "before_public_event_sha256", "public_event_sha256", "action",
              "parent_action_event", "initial_payload_ids", "history_action_payload_ids",
              "current_payload_ids", "terminal_kind", "private_column_id")
    need(len(record["controller_events"]) == len(original["controller_events"]) == 127,
         "all_actual_events")
    for current, previous in zip(record["controller_events"], original["controller_events"]):
        need(all(current[k] == previous[k] for k in fields), "same_physical_observation_sequence")
        need(current["promise_process_id"] == catalog.identity
             and current["promise_value_not_yet_installed"] is False, "promise_actually_consumed")
        public = current["public_view"]
        need(set(public) == set(PUBLIC_FIELDS)
             and not any(k in public for k in PRIVATE_FIELDS_NEVER_PUBLIC), "public_view_only")
        need(public["column_revealed_to_evaluator"] or public["revealed_column_id"] is None,
             "selected_J_not_published_before_declared_reveal")
        if public["probability_mode"] == "unknown_preaction_error_rate":
            need(public["promise_value"] is None and public["probability_A"] is None
                 and public["recursive_value_intervals"] is None, "unknown_rate_has_no_point_claim")
    need(record["public_event_views"] == [e["public_view"] for e in record["controller_events"]],
         "actual_evaluator_export_not_private_event_records")
    record["promise_postimage_scope"] = {
        "same_complete_conditional_physical_law": True,
        "new_probability_source_or_fee_measured": False,
        "fixed_catalog_only": True, "general_optimum_or_deployment": False,
        "evaluator_receives_only": "public_event_views", "record_itself_is_private_audit": True}
    return record
