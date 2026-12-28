"""Exactly one actual producer and two continuing-owner state transitions."""
from dataclasses import asdict

from research.cell_federation.memory_router_adapter.records import decoded, require
from ..online_head_owner.records_v1 import CENTER, WITNESS_QUERY
from ..ridge_producer_v1.codec_v1 import words


def transition(control, k, candidate):
    owner, row = control.owner, control.protocol["transitions"][k]
    before, history = owner.snapshot(), owner.histories()
    require(row["clock"] == before.transition == k, "registered_bridge_clock")
    ages = tuple(tuple(row[name]) for name in ("value_ages", "feature_ages", "memory_ages"))
    state_history = dict(history["states"])
    indices = tuple(tuple(k-age for age in vector) for vector in ages)
    materialized = tuple(tuple(state_history[t][c] for c, t in enumerate(vector))
                         for vector in indices)
    model = control.source if k == 0 else candidate
    result = control.action("transition_"+str(k),
        lambda:owner.advance(value_ages=ages[0], feature_ages=ages[1], memory_ages=ages[2],
                             parameter_age=row["parameter_age"], expected=before))
    control.retain_return("transition_"+str(k), result)
    after = result["snapshot"]
    require(result["actual_map"]["clock"] == row["actual_map_clock"]
            and result["actual_map"]["prefix"] == row["actual_map_prefix"]
            and result["actual_map"]["model"] == model.identity
            and result["indices"] == indices and result["states"] == materialized
            and result["prestate"] == before.state
            and after.transition == k+1 and after.revision == before.revision+1
            and after.active.gain.model == candidate and after.pending is None
            and after.prefix == row["published_prefix"] == 49152
            and after.active.generation == 1, "actual_bridge_adoption_and_execution_clock")
    cells = tuple(row["blocks"])
    require(cells == (2*k, 2*k+1), "registered_two_block_schedule")
    latest = owner.histories()["latest"]
    for cell in range(4):
        if cell not in cells:
            require(after.state[2*cell:2*cell+2] == before.state[2*cell:2*cell+2],
                    "unupdated_cell_original_state")
            continue
        item = latest[cell]
        require(item.published_at == k+1 and item.executed_map.clock == row["actual_map_clock"]
                and item.executed_map.prefix == row["actual_map_prefix"]
                and item.executed_map.version.gain.model == model
                and item.indices == indices
                and (item.values, item.features, item.memory) == materialized
                and item.pair_response.result == after.state[2*cell:2*cell+2]
                and model.contains(item.feedback.endpoint)
                and item.feedback.raw_logits_q24 == tuple(row["raw_readout_oracle"]),
                "actual_latest_readout_pair_and_materializations")
    published = [decoded(raw) for raw in owner.events()
                 if decoded(raw)["event"] == "editable_transition_publication_ready"][-1]
    keys = published["data"]["model_authority"]["keys"]
    require(all(asdict(value.endpoint(WITNESS_QUERY).authority_key(control.port.build_identity))
                in keys for value in (control.source, candidate)),
            "same_current_authority_for_active_pending_and_used_sources")
    if k == 0:
        require(owner.histories()["state_models"] == (control.source.identity,),
                "adopted_model_not_yet_used_for_state")
    else:
        require(set(owner.histories()["state_models"]) ==
                {control.source.identity, candidate.identity}, "both_actual_state_lineage_sources")
        require(materialized[2][1] == CENTER[1]
                and indices[2][1] == 0, "new_model_actual_old_memory_coordinate")
    control.capture("transition_"+str(k))
    return result


def run_case(control):
    owner = control.owner
    entered = control.action("enter", lambda:owner.enter(control.source,
                                                       expected=owner.snapshot()))
    control.retain_return("enter", entered)
    require(entered.transition == 0 and entered.prefix == 0 and entered.state == CENTER
            and entered.active.generation == 0 and entered.pending is None
            and entered.active.gain.model == control.source
            and entered.anchor.endpoint.query == WITNESS_QUERY
            and entered.anchor.raw_logits_q24 ==
                tuple(control.protocol["source"]["source_readout_oracle"]),
            "actual_source_anchor_and_single_cold_owner")
    control.capture("entered")
    candidate = control.produce(entered)
    require(words(candidate.artifact)[9:] ==
            tuple(control.protocol["candidate_oracle"]["head_words"]),
            "actual_returned_candidate_matches_refusal_oracle")
    control.capture("producer_returned")
    require(owner.snapshot() is entered, "original_snapshot_not_reconstructed")
    ready = control.action("stage_actual_candidate",
                           lambda:owner.stage(candidate, expected=entered))
    control.retain_return("stage", ready)
    staged = ready["snapshot"]
    require(ready["status"] == "ready"
            and ready["reason"] == "uniform_bound_and_separating_witness"
            and staged.state == entered.state and staged.transition == 0
            and staged.active is entered.active and staged.prefix == 0
            and staged.revision == entered.revision+1 and staged.pending is not None,
            "actual_stage_only_metadata_pending")
    native = staged.pending.native
    require(ready["native"] == native.identity and native.active_model == control.source
            and native.candidate_model == candidate
            and native.raw_selected_bounds == (16384, 0, 0, 0)
            and native.numerator == 49152 and native.witness_cell == 0
            and native.expected_frontier == entered.frontier
            and native.expected_frontier != staged.frontier
            and len(native.witness_origins) == 2
            and all(x.endpoint.query == WITNESS_QUERY for x in native.witness_origins),
            "actual_native_whole_active_admission_and_original_frontier")
    require(native.witness_origins[0].raw_logits_q24 == (4090*4096, -(1<<24), 1<<23, -(1<<23))
            and native.witness_origins[1].raw_logits_q24 == (4094*4096, -(1<<24), 1<<23, -(1<<23)),
            "actual_common_corner_separating_predictions")
    control.capture("staged")
    transition(control, 0, candidate)
    transition(control, 1, candidate)
    final = owner.snapshot()
    history = owner.histories()
    require(tuple(item.clock for item in history["maps"]) == (1, 2)
            and tuple(item.executed_map.clock for item in history["latest"]) == (0, 0, 1, 1)
            and tuple(item.executed_map.prefix for item in history["latest"]) == (0, 0, 49152, 49152),
            "actual_old_latest_map_outlives_parameter_history")
    sealed = control.action("seal", lambda:owner.seal(expected=final))
    from research.cell_federation.memory_router_adapter.io_bound import publish_json
    publish_json(control.root/"OWNER_SEAL.json", sealed)
    require(owner.snapshot() is final, "journal_seal_not_state_publication")
    control.capture("sealed")
    return dict(status="passed", source_model=control.source.identity,
        candidate_model=candidate.identity, actual_recipe=control.recipe,
        original_snapshot_bound=True, actual_transitions=2,
        actual_parameter_clocks=(0, 1), actual_map_prefixes=(0, 49152),
        final_prefix=final.prefix, source_serving_generation=1,
        candidate_serving_generation=2, final_logical_generation=final.active.generation,
        latest_retained_old_map=True, final_state=final.state, owner_seal=sealed,
        no_counterfactual_prediction=True, convergence_required=False,
        candidate_source="actual one-proposal native returned bytes",
        synthetic_integration_only=True, independent_user_utility=False,
        reward_eligibility=False, paired_speed_comparison=False)
