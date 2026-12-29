"""Literal four-transition trace plus one additional actual witness refusal."""
from dataclasses import asdict
from fractions import Fraction as F

from research.cell_federation.memory_router_adapter.records import (
    decoded, require)
from .records_v1 import CENTER, Q, NativeDecision, WITNESS_QUERY


def decision(control, identifier):
    # Read-only control observation of already returned private evidence.
    # This does not construct or grant a port-issued object.
    with control.port._lock:
        value = control.port._decisions.get(identifier)
        require(type(value) is NativeDecision and value.identity == identifier,
                "actual_returned_native_decision_present")
        return value


def stage(control, name, model, status, reason):
    before = control.owner.snapshot()
    result = control.action(name, lambda:control.owner.stage(model, expected=before))
    control.retain_return(name, result)
    after = result["snapshot"]
    require(result["status"] == status and result["reason"] == reason
            and after.revision == before.revision+1
            and after.transition == before.transition and after.state == before.state
            and after.active is before.active and after.prefix == before.prefix,
            "stage_status_and_metadata_only_publication:"+name)
    control.capture(name)
    return result


def transition(control, k):
    owner, plan = control.owner, control.protocol
    before, history = owner.snapshot(), owner.histories()
    require(before.transition == k, "literal_transition_clock")
    row = plan["transitions"][k]
    ages = tuple(tuple(row[key]) for key in ("value_ages", "feature_ages", "memory_ages"))
    old_states = dict(history["states"])
    expected_indices = tuple(tuple(k-age for age in vector) for vector in ages)
    expected_materialization = tuple(tuple(old_states[t][c] for c, t in enumerate(vector))
                                     for vector in expected_indices)
    result = control.action("transition_"+str(k), lambda:owner.advance(
        value_ages=ages[0], feature_ages=ages[1], memory_ages=ages[2],
        parameter_age=row["parameter_age"], expected=before))
    control.retain_return("transition_"+str(k), result)
    after = result["snapshot"]
    expected_case = plan["cases"][1]
    expected_q = expected_case["expected_parameter_clocks"][k]
    expected_model = control.models[expected_case["expected_executed_models"][k]]
    expected_active = control.models[expected_case["expected_active_after_each_transition"][k]]
    require(result["actual_map"]["clock"] == expected_q
            and result["actual_map"]["model"] == expected_model.identity
            and result["actual_map"]["prefix"] == (0 if k < 3 else 36864)
            and result["indices"] == expected_indices
            and result["states"] == expected_materialization
            and result["prestate"] == before.state
            and after.transition == k+1 and after.revision == before.revision+1
            and after.active.gain.model == expected_active and after.pending is None
            and after.prefix == expected_case["expected_prefix_after_each_transition"][k],
            "actual_old_map_three_read_clocks_and_publication")
    cells = (2*(k % 2), 2*(k % 2)+1)
    latest = owner.histories()["latest"]
    for cell in range(4):
        if cell not in cells:
            require(after.state[2*cell:2*cell+2] == before.state[2*cell:2*cell+2],
                    "unupdated_cells_retained")
            continue
        item = latest[cell]
        require(item.published_at == k+1 and item.executed_map.clock == expected_q
                and item.executed_map.prefix == result["actual_map"]["prefix"]
                and item.executed_map.version.gain.model == expected_model
                and item.indices == expected_indices
                and (item.values, item.features, item.memory) == expected_materialization
                and item.pair_response.result == after.state[2*cell:2*cell+2]
                and expected_model.contains(item.feedback.endpoint),
                "actual_latest_pair_and_map_retained")
    rows = [decoded(raw) for raw in owner.events()
            if decoded(raw)["event"] == "editable_transition_publication_ready"]
    observed_keys = rows[-1]["data"]["model_authority"]["keys"]
    needed = (control.models["base"], control.models["plus"]) if k >= 1 else (control.models["base"],)
    require(all(asdict(model.endpoint(WITNESS_QUERY).authority_key(control.port.build_identity))
                in observed_keys for model in needed), "active_and_executed_source_scope")
    control.capture("transition_"+str(k))
    return result


def actual_four_steps(control):
    owner = control.owner
    entered = control.action("enter", lambda:owner.enter(control.models["base"],
                                                       expected=owner.snapshot()))
    control.retain_return("enter", entered)
    require(entered.transition == 0 and entered.prefix == 0 and entered.state == CENTER
            and entered.active.generation == 0 and entered.pending is None
            and entered.anchor.drive_q24 == (4090*4096,)*4
            and entered.anchor.raw_logits_q24 == (4090*4096,)*4
            and entered.anchor.endpoint.query == WITNESS_QUERY,
            "actual_native_corner_anchor_and_cold_entry")
    control.capture("entered")
    transition(control, 0)
    ready = stage(control, "stage_plus", control.models["plus"], "ready",
                  "uniform_bound_and_separating_witness")
    pending = ready["snapshot"].pending
    native = decision(control, ready["native"])
    require(pending.native is native and native.raw_selected_bounds == (12288,)*4
            and native.numerator == 36864 and native.witness_cell == 0
            and len(native.witness_origins) == 2
            and native.active_model == control.models["base"]
            and native.candidate_model == control.models["plus"],
            "native_positive_drift_and_corner_witness")
    far = stage(control, "stage_far", control.models["far"], "refused",
                "uniform_active_bound_over_budget")
    far_native = decision(control, far["native"])
    require(far["snapshot"].pending is pending and far_native.raw_selected_bounds == (24576,)*4
            and far_native.numerator == 73728 and far_native.witness_origins == ()
            and far_native.active_model == control.models["base"],
            "same_active_aggregate_refusal_without_witness")
    alias = stage(control, "stage_active_alias", control.models["active_alias"], "alias",
                  "proved_zero_selected_head_bound")
    alias_native = decision(control, alias["native"])
    require(alias["snapshot"].pending is pending and alias_native.numerator == 0
            and alias_native.raw_selected_bounds == (0,)*4 and alias_native.witness_origins == (),
            "recognized_alias_preserves_exact_pending")
    native_before = len(control.port.status()["attempts"])
    same = stage(control, "stage_already_pending", control.models["plus"], "already_pending",
                 "exact_pending_provenance")
    conflict = stage(control, "stage_pending_conflict", control.models["pending_conflict"],
                     "refused", "pending_provenance_conflict")
    require(same["snapshot"].pending is pending and conflict["snapshot"].pending is pending
            and same["native"] is None and conflict["native"] is None
            and len(control.port.status()["attempts"]) == native_before,
            "pending_identity_paths_no_new_native_call")
    require(owner.snapshot().frontier != pending.native.expected_frontier
            and owner.snapshot().active.identity == pending.active_version
            and owner.snapshot().prefix == 0,
            "pending_original_frontier_survives_metadata_revisions")
    transition(control, 1)
    require(owner.histories()["state_models"] == (control.models["base"].identity,)
            and owner.snapshot().active.gain.model == control.models["plus"],
            "active_unexecuted_model_distinct_from_used_state_lineage")
    transition(control, 2)
    transition(control, 3)
    history = owner.histories()
    require(set(history["state_models"]) ==
            {control.models["base"].identity, control.models["plus"].identity},
            "actual_old_and_new_source_lineage_retained")
    minimum = history["states"][0][0]
    require(minimum == 2
            and all(item.executed_map.clock == 1 and item.executed_map.prefix == 0
                    for item in history["latest"][:2])
            and any(t < minimum for item in history["latest"][:2]
                    for t in item.indices[2]), "latest_materialization_outlives_D_and_P_history")
    diagnosis = control.action("diagnose", lambda:owner.diagnose(expected=owner.snapshot()))
    control.retain_return("diagnose", diagnosis)
    diagnostic = diagnosis["diagnostic"]
    require(diagnostic["available"] is True and diagnostic["new_model_calls"] == 0
            and diagnostic["new_pair_calls"] == 0
            and tuple(row["actual_map_clock"] for row in diagnostic["details"]) == (1, 1, 3, 3)
            and tuple(row["drift_prefix_difference"] for row in diagnostic["details"])
                == (36864, 36864, 0, 0)
            and diagnostic["bound"] == F(max(diagnostic["numerators"]), 34*Q)
            and diagnostic["passed"] == (max(diagnostic["numerators"]) <= 17*(1 << 21)),
            "actual_latest_continuous_proxy_residual_clock")
    control.capture("diagnosed")
    return dict(status="passed", actual_transition_clocks=(0, 1, 2, 3),
        actual_parameter_clocks=(0, 1, 1, 3), final_prefix=owner.snapshot().prefix,
        latest_outlives_pruned_history=True, diagnostic=diagnostic,
        convergence_at_four_steps_required=False,
        synthetic_head_not_learned_from_user_tasks=True)


def inconclusive_witness(control):
    before = control.owner.snapshot()
    result = stage(control, "stage_corner_equal", control.models["corner_equal"], "refused",
                   "no_proved_function_change_at_registered_corner")
    native = decision(control, result["native"])
    require(native.raw_selected_bounds == (8192,)*4 and native.numerator == 24576
            and native.witness_cell is None and len(native.witness_origins) == 2
            and all(origin.endpoint.query == WITNESS_QUERY for origin in native.witness_origins)
            and native.witness_origins[0].raw_logits_q24 == (4093*4096,)*4
            and native.witness_origins[1].raw_logits_q24 == (4093*4096,)*4
            and native.witness_origins[0].drive_q24 == native.witness_origins[1].drive_q24
            and result["snapshot"].pending is None and before.pending is None,
            "positive_bound_but_actual_registered_corner_inconclusive")
    sealed = control.action("seal", lambda:control.owner.seal(expected=control.owner.snapshot()))
    from research.cell_federation.memory_router_adapter.io_bound import publish_json
    publish_json(control.root/"OWNER_SEAL.json", sealed)
    control.capture("sealed")
    return dict(status="passed", actual_witness_predictions=2, selected_bounds=(8192,)*4,
        numerator=24576, function_equivalence_proved=False,
        state_transition_unchanged=control.owner.snapshot().transition == before.transition,
        source_state_prefix_preserved=True, owner_seal=sealed)
