"""One bounded exact catalog qualification and Bellman-safe export.

This source has no command-line entry and does not run on import. The separate
frozen entry/parent controls its single invocation and final execution guards.
"""
import time
from catalog_contracts import Budget, need, digest_object
from catalog_domain import load_catalog, make_envelopes, NODES, LAWS
from fixed_law_envelope_core import prepare_fixed_law, full_bounds, child_bounds, pack_bound
from catalog_qualification import check_bound_against_saved
from bellman_safe_actions import verify_saved_reference, export_advantages, annotate_saved_policies
from value_io import Evidence


def completed_count_gate(protocol, budget):
    for name, expected in protocol["expected_complete_counts"].items():
        need(budget.counts[name] == expected, "complete semantic count: " + name)
    counts = budget.counts
    n = protocol["domain"]["states"]
    legal = counts["common_safe_action_checks"]
    need(counts["advantage_entries_constructed"] == 2 * legal and
         counts["advantage_sign_checks"] == 2 * legal and
         counts["common_safe_law_sign_checks"] == 2 * legal,
         "complete legal-action tables under both laws")
    need(counts["row_backups_advantage"] == 2 * legal - 2 * n,
         "all non-R3 legal actions computed exactly once per law")
    need(counts["row_backups_total"] == counts["row_backups_bounds"] +
         counts["row_backups_baseline"] + counts["row_backups_advantage"],
         "complete phase-separated row-call accounting")


def run(raw_inputs, protocol, output_root):
    need(protocol["schema"] == "hepta.saved-policy-catalog.exact-dag-qualification.v2",
         "frozen scientific protocol schema")
    budget = Budget(protocol["arithmetic_budget"])
    evidence = Evidence(output_root, protocol["output_limits"]["total_bytes"],
                        protocol["output_limits"]["per_file_bytes"])
    completed_nodes = []
    completed_phases = []
    checks_passed = True
    baseline_verified = False
    exception = None
    catalog = None
    result = None
    try:
        evidence.event({"event": "WORKER_STARTED", "key": protocol["scientific_key"],
                        "domain": "finite_saved_policy_catalog", "target_models_called": 0})
        catalog = load_catalog(raw_inputs, protocol["inputs"], protocol["domain"], budget)
        evidence.json("INPUT_DOMAIN_BINDING.json", {
            "domain": catalog.identity.__dict__, "provenance": catalog.provenance,
            "inputs": {k: {"bytes": p["bytes"], "sha256": p["sha256"]}
                       for k, p in catalog.input_pins.items()},
            "old_model_decisions_preserved": True,
        })
        completed_phases.append("twelve_inputs_and_six_original_value_vectors")
        evidence.event({"event": "INPUT_DOMAIN_BOUND", "domain_digest": catalog.identity.digest,
                        "budget": budget.snapshot()})
        envelopes = make_envelopes(catalog, budget)
        laws = {}
        for name in LAWS:
            evidence.event({"event": "LAW_PREPARATION_INTENT", "law": name})
            laws[name] = prepare_fixed_law(catalog.world["raw_laws"][name],
                catalog.world["states"], catalog.world["masks"], catalog.identity, name, budget)
            evidence.event({"event": "LAW_PREPARATION_COMPLETED", "law": name,
                            "law_identity": laws[name].identity,
                            "raw_law_digest": laws[name].raw_law_digest,
                            "budget": budget.snapshot()})
        completed_phases.append("two_original_laws_prepared")
        bound_checks = []
        all_bound_metadata = []
        for name in LAWS:
            law = laws[name]
            cache = {}
            for node_id, parent_id, members in NODES:
                envelope = envelopes[node_id]
                parent = None if parent_id is None else cache[parent_id]
                evidence.event({"event": "BOUND_NODE_INTENT", "law": name,
                                "node_id": node_id, "parent_node_id": parent_id})
                if parent is None:
                    bound = full_bounds(law, envelope, budget)
                else:
                    bound = child_bounds(law, parent, envelope, budget)
                # Commit an immutable completed cache only after the whole node returns.
                cache[node_id] = bound
                raw_pin = evidence.json("bounds/" + name + "/" + node_id + ".json",
                                        pack_bound(bound))
                check = check_bound_against_saved(catalog, name, bound, parent, budget)
                check_pin = evidence.json("checks/" + name + "/" + node_id + ".json", check)
                checks_passed = checks_passed and check["passed"]
                bound_checks.append({"law": name, "node_id": node_id,
                                     "passed": check["passed"],
                                     "failure_count": check["failure_count"], "pin": check_pin})
                record = {"law": name, "node_id": node_id,
                          "parent_node_id": parent_id, "members": list(members),
                          "bound_pin": raw_pin, "checks_pin": check_pin,
                          "changed_states": len(bound.changed_states),
                          "recomputed_states": len(bound.recomputed_states_descending)}
                completed_nodes.append(record)
                all_bound_metadata.append(record)
                evidence.event({"event": "BOUND_NODE_COMPLETED", **record,
                                "budget": budget.snapshot()})
        completed_phases.append("ten_catalog_bounds_and_all_saved_value_comparisons")
        evidence.json("BOUND_TREE_AND_QUALIFICATION.json", {
            "domain_kind": "finite_saved_policy_catalog", "nodes": all_bound_metadata,
            "checks": bound_checks, "all_bounds_qualified": checks_passed,
            "singletons_have_independent_saved_gold": True,
            "original_evaluate_called": False,
        })
        evidence.event({"event": "SAVED_R3_BELLMAN_SUBSTITUTION_INTENT"})
        baseline_verified, baseline_backups, baseline_reports = verify_saved_reference(
            catalog, laws, budget)
        for name in LAWS:
            evidence.json("baseline/" + name + ".json", baseline_reports[name])
        completed_phases.append("all_state_saved_R3_Bellman_substitution")
        evidence.event({"event": "SAVED_R3_BELLMAN_SUBSTITUTION_COMPLETED",
                        "all_equal": baseline_verified, "budget": budget.snapshot()})
        if baseline_verified:
            evidence.event({"event": "ALL_LEGAL_ADVANTAGES_INTENT"})
            advantages, advantage_reports, common = export_advantages(
                catalog, laws, baseline_backups, baseline_verified, budget)
            for name in LAWS:
                evidence.json("advantages/" + name + ".json", advantage_reports[name])
            evidence.json("COMMON_TWO_LAW_SAFE_ACTIONS.json", common)
            completed_phases.append("all_legal_advantages_and_common_safe_sets")
            evidence.event({"event": "ALL_LEGAL_ADVANTAGES_COMPLETED",
                            "budget": budget.snapshot()})
            evidence.event({"event": "SIX_SAVED_POLICY_REACHABILITY_INTENT"})
            annotations = annotate_saved_policies(catalog, laws, advantages, budget)
            for key, value in annotations.items():
                arm, name = key.split("/")
                evidence.json("saved_policy_local_witnesses/" + name + "/" + arm + ".json",
                              value)
            completed_phases.append("six_saved_policy_positive_support_BFS_and_local_witnesses")
            evidence.event({"event": "SIX_SAVED_POLICY_REACHABILITY_COMPLETED",
                            "budget": budget.snapshot()})
        else:
            evidence.event({"event": "SAFE_ACTION_EXPORT_BLOCKED",
                            "reason": "saved baseline failed exact all-state Bellman equality"})
        if baseline_verified:
            completed_count_gate(protocol, budget)
        budget.check()
        result = {
            "schema": protocol["schema"], "scientific_key": protocol["scientific_key"],
            "status": ("FINITE_SAVED_CATALOG_DAG_QUALIFIED_AND_SAFE_ACTIONS_EXPORTED"
                       if checks_passed and baseline_verified else "QUALIFICATION_FAILED"),
            "worker_passed": checks_passed and baseline_verified,
            "execution_contract_status": "entry_and_parent_ending_guards_pending",
            "domain_digest": catalog.identity.digest, "domain_kind": catalog.identity.kind,
            "case_id": catalog.identity.case_id, "states": catalog.identity.states,
            "root": catalog.identity.root, "laws": list(LAWS),
            "completed_nodes": completed_nodes, "completed_phases": completed_phases,
            "all_catalog_bounds_qualified": checks_passed,
            "saved_R3_Bellman_equalities_all_verified": baseline_verified,
            "safe_action_export_completed": baseline_verified,
            "original_policy_evaluate_calls": 0, "Actor_calls": 0, "native_calls": 0,
            "model_forward_calls": 0, "optimizer_calls": 0, "training_steps": 0,
            "new_policy_candidates": 0, "new_checkpoints": 0,
            "forward_occupancy_propagations": 0,
            "scientific_scope": "new exact min/max DAG recurrences, direct substitutions, action advantages and reachability on one existing saved world",
            "Q_coordinate_domain_qualified": False, "registered_NDU_qualified": False,
            "quality_or_deployment_adoption": False,
            "negative_local_witness_implies_final_value_loss": False,
            "budget": budget.snapshot(),
        }
    except BaseException as error:
        exception = type(error).__name__ + ": " + str(error)
        result = {
            "schema": protocol.get("schema"), "scientific_key": protocol.get("scientific_key"),
            "status": "FAILED_WITH_RETAINED_PREFIX", "worker_passed": False,
            "execution_contract_status": "entry_and_parent_ending_guards_pending",
            "error": exception, "completed_nodes": completed_nodes,
            "completed_phases": completed_phases, "budget": budget.snapshot(),
            "completed_prefix_is_not_whole_qualification": True,
            "automatic_retry_authorized": False,
        }
        try:
            evidence.event({"event": "WORKER_EXCEPTION", "error": exception,
                            "budget": budget.snapshot()})
        except BaseException:
            pass
    finally:
        # Hard CPU/wall kills may prevent this block; the parent retains raw prefix files.
        try:
            evidence.event({"event": "WORKER_TERMINAL", "status": result["status"],
                            "completed_node_count": len(completed_nodes)})
            if "EVENTS.jsonl" in evidence.streams:
                evidence.finish("EVENTS.jsonl")
            evidence.json("RESULT.json", result)
            evidence.json("OUTPUT_MANIFEST.json", {
                "schema": "hepta.saved-policy-catalog.worker-output-manifest.v1",
                "files": [evidence.records[name] for name in sorted(evidence.records)],
                "manifest_self_excluded": True,
            })
        finally:
            evidence.close_open()
    return result
