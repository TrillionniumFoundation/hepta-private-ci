"""Prepared saved-event replay. Never imports Torch/T or generates media."""
import episode_policy_adapter as A
from promise_event_compiler import Catalog, MODES, need, pinned, identity, pair
from promise_event_adapter import EpisodePolicyAdapter, PUBLIC_FIELDS, PRIVATE_FIELDS_NEVER_PUBLIC


def replay_saved_column(catalog, plan_raw, graph_raw, graph_pin, *,
                        probability_mode, all_A_catalog=None):
    need(type(catalog) is Catalog, "compiled_catalog")
    wrapper = pinned(graph_raw, graph_pin, 4 << 20)
    domain, root, tree = wrapper["domain"], wrapper["policy_root_key_hex"], wrapper["tree"]
    family = catalog.families[domain, root]
    need(tuple(sorted(identity(graph_raw).items())) in family.saved_column_bindings,
         "same_compiled_original_graph")
    column_id = tree["controller"]["private_column_id"]
    index = family.columns.index(column_id)
    positive = family.probability_A > 0 if index == 0 else family.probability_A < 1
    need(positive, "zero_mass_column_is_validated_offline_not_replayed_as_reachable")
    adapter = EpisodePolicyAdapter(plan_raw, domain, catalog, "complete_column_enumeration",
                                   probability_mode, all_A_catalog)
    payloads = tree["payloads"]
    outputs = [(MODES.index(p["mode"]), bytes.fromhex(p["raw_hex"]), p["decoded_valid"],
                p["decode_status"], p["structural_complete"]) for p in payloads]
    nodes = {n["observation_event"]: n for n in tree["policy_nodes"]}
    mask = bytes.fromhex(tree["root_mask_f32_hex"])
    source = (0, 0, 0) if index == 0 else (0, (1 << 32)-1, (1 << 32)-1)
    root_node = nodes[0]
    state = adapter.begin(bytes.fromhex(root_node["state_f32_hex"]), mask, tuple(outputs[:4]), source)
    need(adapter.base.native(state.inner)["column_id"] == column_id, "same_selected_column")
    states, records = {0: state}, []
    parent = {}
    for e in tree["event_graph"]["decision_edges"]:
        parent[e["to_action_event"]] = e["from_observation_event"]
    for e in tree["event_graph"]["physical_edges"]:
        parent[e["to_observation_or_terminal_event"]] = e["from_action_event"]
    for i, event in enumerate(tree["controller_events"]):
        if i:
            need(parent[i] in states, "saved_topological_order")
            previous = states[parent[i]]
            if event["kind"] == "ACTION":
                node = nodes[parent[i]]
                _, state = adapter.act(previous, bytes.fromhex(node["state_f32_hex"]),
                    node["remaining_refines"], mask, tuple(node["completed_modalities"]),
                    tuple(node["legal_actions"]), sum(node["integer_counts"][:event["action"]]))
            elif event["kind"] == "OBSERVE":
                out = outputs[event["history_action_payload_ids"][-1][1]]
                state = adapter.observe(previous, bytes.fromhex(nodes[i]["state_f32_hex"]), mask, out)
            else:
                need(event["kind"] == "TERMINAL", "finite_replay_kind")
                current = tuple(outputs[j] for j in event["current_payload_ids"])
                out = None if event["action"] == 4 else outputs[event["history_action_payload_ids"][-1][1]]
                state = adapter.observe_terminal(previous, current, out)
            states[i] = state
        meta = adapter.metadata(states[i])
        need(meta["private_column_id"] == column_id
             and meta["public_event_sha256"] == event["public_event_sha256"]
             and meta["phase"] == event["phase"], "same_original_actual_observation")
        public = adapter.public_view(states[i])
        need(public == meta["public_view"] and set(public) == set(PUBLIC_FIELDS)
             and not any(k in public for k in PRIVATE_FIELDS_NEVER_PUBLIC), "only_public_whitelist")
        need(public["column_revealed_to_evaluator"] or public["revealed_column_id"] is None,
             "no_selected_J_before_declared_observation")
        if probability_mode == "unknown_preaction_error_rate":
            need(public["promise_value"] is None and public["probability_A"] is None
                 and public["evaluator_posterior"] is None
                 and public["recursive_value_intervals"] is None,
                 "unknown_rate_does_not_publish_p64_point")
        records.append({"event_for_audit_only": i, "kind": event["kind"],
            "action": event["action"], "phase": meta["phase"],
            "public_event_sha256": meta["public_event_sha256"],
            "private_column_id": column_id,
            "private_column_promise": meta["private_column_promise"],
            "public_view": public, "record_visibility": "private_audit_only"})
    need(len(states) == len(records) == 127, "every_original_micro_event_consumed")
    return {"schema": "hepta.fixed677d.promise-saved-event-replay.v2",
            "catalog_id": catalog.identity, "domain": domain, "policy_root_key_hex": root,
            "column_id": column_id, "events": records,
            "probability_mode": probability_mode,
            "root_quality": (list(map(pair, family.public[family.root_key].quality))
                             if probability_mode == "declared_exact" else None),
            "root_quality_intervals": records[0]["public_view"]["promise_intervals"],
            "original_kappa": list(map(pair, family.original_kappa)),
            "new_model_or_decoder_or_entropy_calls": 0,
            "new_recursive_calls_during_replay": 0,
            "physical_source_probabilities_verified": False,
            "terminal_truth_observed": False, "deployment": False}
