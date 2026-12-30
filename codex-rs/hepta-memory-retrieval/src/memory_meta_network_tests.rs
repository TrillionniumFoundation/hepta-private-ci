//! Original multi-cell shadow regressions using the current typed fixture.

use super::*;

fn meta_policy(
    fixture: &ShadowFixture,
) -> codex_hepta_cognitive_types::memory_meta_network::MemoryMetaNetworkPolicyV1 {
    use codex_hepta_cognitive_types::memory_meta_network::MemoryMetaNetworkPolicyV1;

    MemoryMetaNetworkPolicyV1 {
        schema_version: 1,
        shared_base_digest: fixture.manifest.shared_base_digest,
        encoder_digest: fixture.manifest.encoder_digest,
        encoder_feature_digest: digest("shared-feature"),
        evidence_ledger_digest: digest("evidence-ledger"),
        snapshot_digest: ContractDigestV1::from_digest(fixture.snapshot.snapshot_digest)
            .unwrap_or_else(|error| panic!("snapshot: {error:?}")),
        source_frontier_digest: fixture.manifest.source_frontier_digest,
        forget_frontier_digest: fixture.manifest.forget_frontier_digest,
        graph_generation: fixture.manifest.graph_generation,
        model_generation: fixture.manifest.model_generation,
        maximum_selected_cells: 2,
        maximum_compute_units: 100,
        minimum_relevance_ppm: 100_000,
        minimum_confidence_ppm: 500_000,
        maximum_ood_ppm: 200_000,
    }
}

fn meta_spec(fixture: &ShadowFixture) -> crate::MemoryMetaCellTickSpecV1 {
    crate::MemoryMetaCellTickSpecV1 {
        manifest: fixture.manifest.clone(),
        tick_input: fixture.input.clone(),
        generated_input: fixture.generated.clone(),
        evidence_ledger_digest: digest("evidence-ledger"),
        encoder_feature_digest: digest("shared-feature"),
        support_digest: Some(digest("source-citation")),
        independent_assessment_digest: digest("independent-assessor"),
        relevance_ppm: 850_000,
        resource_cost_units: 20,
        association_group_digest: None,
        contradiction_group_digest: None,
    }
}

#[test]
fn multi_cell_shadow_recall_uses_one_snapshot_and_returns_grounded_route() {
    use codex_hepta_cognitive_types::memory_meta_network::MemoryMetaRouteDispositionV1;

    let fixture = shadow_fixture(/*with_candidate*/ true);
    let first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();

    let result = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[second, first],
    )
    .unwrap_or_else(|error| panic!("meta shadow batch: {error:?}"));

    assert_eq!(result.cell_ticks.len(), 2);
    assert!(
        result
            .cell_ticks
            .iter()
            .all(|tick| { tick.receipt.status == MemoryCellStatusV1::Selected })
    );
    assert_eq!(result.routing.receipt.resource_used_units, 40);
    assert!(
        result
            .routing
            .receipt
            .decisions
            .iter()
            .all(|decision| { decision.disposition == MemoryMetaRouteDispositionV1::Selected })
    );
    assert!(!result.routing.receipt.production_activation_allowed);
    assert!(!result.routing.authority.grants_any());
    assert!(result.routing.receipt.validate().is_ok());
}

#[test]
fn multi_cell_shadow_recall_abstains_on_empty_retrieval() {
    let fixture = shadow_fixture(/*with_candidate*/ false);
    let result = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[meta_spec(&fixture)],
    )
    .unwrap_or_else(|error| panic!("empty meta batch: {error:?}"));

    assert_eq!(
        result.cell_ticks[0].receipt.status,
        MemoryCellStatusV1::Abstained
    );
    assert!(result.routing.receipt.abstained);
    assert_eq!(result.routing.receipt.resource_used_units, 0);
}

#[test]
fn multi_cell_parent_cycle_rejects_before_any_shadow_tick() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    first.generated_input.batches.clear();
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    first.manifest.parent_cell_id = Some(second.manifest.cell_id.clone());
    second.manifest.parent_cell_id = Some(first.manifest.cell_id.clone());
    let result = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
    );
    assert!(matches!(
        result,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta parent cycle"
            )
        ))
    ));
}

#[test]
fn multi_cell_shadow_preflight_rejects_stale_frontier_and_duplicates() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut spec = meta_spec(&fixture);
    spec.manifest.forget_frontier_digest = digest("old-forget");
    spec.tick_input.forget_frontier_digest = digest("old-forget");

    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[spec],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta evidence or generation drift"
            )
        ))
    ));

    let spec = meta_spec(&fixture);
    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[spec, meta_spec(&fixture)],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::DuplicateIdentity(
                "memory meta cell"
            )
        ))
    ));
}

#[test]
fn multi_cell_shadow_preflight_rejects_late_invalid_tick_before_first_retrieval() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    // If the first tick ran, its empty generated source would fail as a Tick error.
    first.generated_input.batches.clear();

    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    second.tick_input.logical_sequence = 0;

    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::ZeroValue("logicalSequence")
        ))
    ));
}

#[test]
fn multi_cell_shadow_preflight_rejects_late_generation_and_cost_before_first_tick() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    first.generated_input.batches.clear();

    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    second.tick_input.model_generation = generation(/*value*/ 2);
    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second.clone()],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta tick binding"
            )
        ))
    ));

    second.tick_input.model_generation = second.manifest.model_generation;
    second.resource_cost_units = 0;
    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[meta_spec(&fixture), second.clone()],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Invalid(
                "memory meta candidate cost"
            )
        ))
    ));

    second.resource_cost_units = 20;
    second.relevance_ppm = 1_000_001;
    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[meta_spec(&fixture), second],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Invalid(
                "memory meta candidate relevance"
            )
        ))
    ));
}

#[test]
fn multi_cell_shadow_preflight_rejects_late_forged_cue_and_objective_before_any_tick() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    // No early tick may run: the first Cell has an invalid generated source.
    first.generated_input.batches.clear();
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();

    second.tick_input.cue_digest = digest("forged-late-cue");
    let forged_cue = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first.clone(), second.clone()],
    );
    assert!(matches!(
        forged_cue,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick cue or objective"
            )
        ))
    ));

    second.tick_input.cue_digest = meta_spec(&fixture).tick_input.cue_digest;
    second.tick_input.objective_digest = digest("forged-late-objective");
    let forged_objective = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
    );
    assert!(matches!(
        forged_objective,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick cue or objective"
            )
        ))
    ));
}

#[test]
fn pre_tick_shadow_skips_non_admitted_cell_execution_and_is_order_independent() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    second.relevance_ppm = 700_000;
    // This generated candidate set cannot pass a tick, so success proves
    // that the deferred Cell was not executed.
    second.generated_input.batches.clear();

    let mut policy = meta_policy(&fixture);
    policy.maximum_selected_cells = 1;
    let plan_a = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.snapshot,
        &[first.clone(), second.clone()],
    )
    .unwrap_or_else(|error| panic!("pre-tick plan: {error:?}"));
    let plan_b = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.snapshot,
        &[second.clone(), first.clone()],
    )
    .unwrap_or_else(|error| panic!("reverse plan: {error:?}"));
    assert_eq!(plan_a, plan_b);
    assert_eq!(
        plan_a.admitted_cell_ids,
        vec![first.manifest.cell_id.clone()]
    );
    assert_eq!(
        plan_a.deferred_cell_ids,
        vec![second.manifest.cell_id.clone()]
    );
    assert_eq!(plan_a.reserved_compute_units, 20);
    assert!(plan_a.current_snapshot_immutable);
    assert!(!plan_a.production_activation_allowed);

    let outcome = crate::run_memory_meta_preselected_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[second.clone(), first],
    )
    .unwrap_or_else(|error| panic!("preselected tick: {error:?}"));
    assert_eq!(outcome.pre_tick_plan, plan_a);
    assert_eq!(outcome.batch.cell_ticks.len(), 1);
    assert_eq!(outcome.batch.routing.receipt.decisions.len(), 1);
    assert_eq!(outcome.batch.routing.receipt.resource_used_units, 20);
    assert!(!outcome.batch.routing.authority.grants_any());

    let mut changed = second;
    changed.relevance_ppm += 1;
    let changed_plan = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.snapshot,
        &[meta_spec(&fixture), changed],
    )
    .unwrap_or_else(|error| panic!("changed metadata: {error:?}"));
    assert_ne!(
        plan_b.admission_input_digest,
        changed_plan.admission_input_digest
    );
    assert_ne!(
        plan_b.admission_plan_digest,
        changed_plan.admission_plan_digest
    );
}

#[test]
fn pre_tick_shadow_replays_complete_admission_and_rejects_forged_plans() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    let cells = vec![first, second];
    let policy = meta_policy(&fixture);
    let plan = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.snapshot,
        &cells,
    )
    .unwrap_or_else(|error| panic!("admission plan: {error:?}"));

    // Rehydration is independent of caller-provided Cell order.
    plan.validate_against(&policy, &fixture.cue, &fixture.snapshot, &cells)
        .unwrap_or_else(|error| panic!("admission replay: {error:?}"));
    let reversed = vec![cells[1].clone(), cells[0].clone()];
    plan.validate_against(&policy, &fixture.cue, &fixture.snapshot, &reversed)
        .unwrap_or_else(|error| panic!("reverse admission replay: {error:?}"));

    // Even an unchanged digest cannot excuse a modified selected set or
    // reservation accounting. Recompute against original complete inputs.
    let mut forged = plan.clone();
    forged.admitted_cell_ids.pop();
    assert!(matches!(
        forged.validate_against(&policy, &fixture.cue, &fixture.snapshot, &cells),
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick source binding"
            )
        ))
    ));

    let mut forged = plan.clone();
    forged.reserved_compute_units += 1;
    assert!(matches!(
        forged.validate_against(&policy, &fixture.cue, &fixture.snapshot, &cells),
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick source binding"
            )
        ))
    ));

    let mut forged = plan.clone();
    forged.production_activation_allowed = true;
    assert!(matches!(
        forged.validate_against(&policy, &fixture.cue, &fixture.snapshot, &cells),
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick authority"
            )
        ))
    ));

    let mut stale_cells = cells;
    stale_cells[1].relevance_ppm -= 1;
    assert!(matches!(
        plan.validate_against(&policy, &fixture.cue, &fixture.snapshot, &stale_cells),
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick source binding"
            )
        ))
    ));
}

#[test]
fn pre_tick_shadow_suppresses_conflicted_cells_without_running_their_tics() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    first.contradiction_group_digest = Some(digest("unresolved-dispute"));
    second.contradiction_group_digest = first.contradiction_group_digest;
    first.generated_input.batches.clear();
    second.generated_input.batches.clear();

    let outcome = crate::run_memory_meta_preselected_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[second, first],
    )
    .unwrap_or_else(|error| panic!("conflict suppression: {error:?}"));
    assert!(outcome.pre_tick_plan.admitted_cell_ids.is_empty());
    assert_eq!(outcome.pre_tick_plan.deferred_cell_ids.len(), 2);
    assert_eq!(outcome.pre_tick_plan.reserved_compute_units, 0);
    assert!(outcome.batch.cell_ticks.is_empty());
    assert!(outcome.batch.routing.receipt.abstained);
    assert!(!outcome.batch.routing.authority.grants_any());
}

#[test]
fn pre_tick_shadow_rejects_invalid_non_admitted_cue_and_stale_forget_frontier() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    second.relevance_ppm = 1;
    second.tick_input.cue_digest = digest("forged-cue");

    let rejected = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.snapshot,
        &[first.clone(), second.clone()],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick cue or objective"
            )
        ))
    ));

    second.tick_input.cue_digest = first.tick_input.cue_digest;
    second.manifest.forget_frontier_digest = digest("stale-forget");
    second.tick_input.forget_frontier_digest = digest("stale-forget");
    let rejected = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.snapshot,
        &[first, second],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta evidence or generation drift"
            )
        ))
    ));
}

#[test]
fn all_deferred_shadow_rejects_invalid_runtime_policies_before_any_verification() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let policy = meta_policy(&fixture);
    let mut deferred = meta_spec(&fixture);
    deferred.support_digest = None;
    deferred.generated_input.batches.clear();

    let mut invalid_retrieval = fixture.policy.clone();
    invalid_retrieval.maximum_results = 0;
    let rejected = crate::run_memory_meta_preselected_shadow_v1(
        &policy,
        &fixture.cue,
        &invalid_retrieval,
        &fixture.snapshot,
        &fixture.dynamics,
        &[deferred.clone()],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Invalid(
                "memory meta retrieval policy"
            )
        ))
    ));

    let mut invalid_dynamics = fixture.dynamics.clone();
    invalid_dynamics.maximum_settling_steps = 0;
    let rejected = crate::run_memory_meta_preselected_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &invalid_dynamics,
        &[deferred],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Invalid(
                "memory meta dynamics policy"
            )
        ))
    ));

    // Even the external evidence owner must not be called on a batch whose
    // shared runtime policy is invalid, regardless of otherwise valid support.
    let mut owner_calls = 0;
    let rejected = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &policy,
        &fixture.cue,
        &invalid_retrieval,
        &fixture.snapshot,
        &fixture.dynamics,
        &[meta_spec(&fixture)],
        |_| {
            owner_calls += 1;
            true
        },
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Invalid(
                "memory meta retrieval policy"
            )
        ))
    ));
    assert_eq!(owner_calls, 0);
}

#[test]
fn pre_tick_shadow_rejects_shared_generation_drift_even_if_every_cell_is_deferred() {
    let mut fixture = shadow_fixture(/*with_candidate*/ true);
    let policy = meta_policy(&fixture);
    let mut deferred = meta_spec(&fixture);
    deferred.support_digest = None;
    deferred.generated_input.batches.clear();

    // This structurally stale snapshot used to pass the metadata-only plan:
    // no admitted Cell meant no runtime tick checked its generation vector.
    fixture.snapshot.generation_vector_digest = Digest32::of_bytes(b"stale-snapshot-vector");
    let rejected = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.snapshot,
        &[deferred],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta shared generation vector"
            )
        ))
    ));
}

#[test]
fn empty_sparse_admission_plan_rejects_replay_for_a_different_cue() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let policy = meta_policy(&fixture);
    let initial =
        crate::plan_memory_meta_pre_ticks_shadow_v1(&policy, &fixture.cue, &fixture.snapshot, &[])
            .unwrap_or_else(|error| panic!("empty original plan: {error:?}"));

    let mut changed_cue = fixture.cue.clone();
    changed_cue.request_digest = Digest32::of_bytes(b"memory-meta-another-request");
    let changed =
        crate::plan_memory_meta_pre_ticks_shadow_v1(&policy, &changed_cue, &fixture.snapshot, &[])
            .unwrap_or_else(|error| panic!("empty changed plan: {error:?}"));

    assert!(initial.admitted_cell_ids.is_empty());
    assert!(changed.admitted_cell_ids.is_empty());
    assert_ne!(
        initial.admission_input_digest,
        changed.admission_input_digest
    );
    assert_ne!(initial.admission_plan_digest, changed.admission_plan_digest);
    assert!(matches!(
        initial.validate_against(&policy, &changed_cue, &fixture.snapshot, &[]),
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick source binding"
            )
        ))
    ));
}

#[test]
fn checked_pre_tick_rejects_late_ledger_denial_before_any_tick() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    // Keep the second Cell's generator structurally valid: the checked path
    // preflights all admitted generators before consulting the evidence owner.
    // An external denial must still reject the entire batch before any tick.
    let denied_id = second.manifest.cell_id.clone();
    let first_id = first.manifest.cell_id.clone();
    let mut checked = Vec::new();

    let rejected = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
        |lookup| {
            checked.push(lookup.cell_id.clone());
            lookup.cell_id != denied_id
        },
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta external evidence rejected"
            )
        ))
    ));
    // Ranked admission order must be deterministic, and no ticks have run.
    assert_eq!(checked, vec![first_id, denied_id]);
}

#[test]
fn checked_pre_tick_binds_exact_ledger_snapshot_and_forget_frontier() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let policy = meta_policy(&fixture);
    let spec = meta_spec(&fixture);
    let mut verified = 0_usize;

    let result = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[spec.clone()],
        |lookup| {
            verified += 1;
            lookup.cell_id == spec.manifest.cell_id
                && Some(lookup.support_digest) == spec.support_digest
                && lookup.evidence_ledger_digest == policy.evidence_ledger_digest
                && lookup.snapshot_digest == policy.snapshot_digest
                && lookup.source_frontier_digest == policy.source_frontier_digest
                && lookup.forget_frontier_digest == policy.forget_frontier_digest
        },
    )
    .unwrap_or_else(|error| panic!("evidence-checked batch: {error:?}"));
    assert_eq!(verified, 2);
    assert_eq!(result.batch.cell_ticks.len(), 1);
    assert_eq!(result.batch.routing.receipt.resource_used_units, 20);
    assert!(!result.batch.routing.authority.grants_any());
    assert!(!result.pre_tick_plan.production_activation_allowed);
}

#[test]
fn checked_record_recall_binds_every_selected_record_to_source_cut() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let policy = meta_policy(&fixture);
    let spec = meta_spec(&fixture);
    let mut support_checks = 0_usize;
    let mut record_lookups = Vec::new();

    let outcome = crate::run_memory_meta_preselected_record_checked_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[spec.clone()],
        |_| {
            support_checks += 1;
            true
        },
        |lookup| {
            record_lookups.push(lookup.clone());
            lookup.cell_id == spec.manifest.cell_id
                && Some(lookup.cell_support_digest) == spec.support_digest
                && lookup.evidence_ledger_digest == policy.evidence_ledger_digest
                && lookup.snapshot_digest == policy.snapshot_digest
                && lookup.source_frontier_digest == policy.source_frontier_digest
                && lookup.forget_frontier_digest == policy.forget_frontier_digest
                && !lookup.record_digest.is_zero()
                && !lookup.support_digests.is_empty()
                && lookup
                    .support_digests
                    .iter()
                    .all(|support| !support.is_zero())
        },
    )
    .unwrap_or_else(|error| panic!("record-checked shadow: {error:?}"));

    assert_eq!(support_checks, 3);
    assert_eq!(outcome.batch.cell_ticks.len(), 1);
    assert!(!record_lookups.is_empty());
    assert_eq!(
        record_lookups.len(),
        outcome.batch.cell_ticks[0].recall.packet.selections.len()
    );
    assert!(record_lookups.iter().all(|lookup| {
        lookup.recall_packet_digest == outcome.batch.cell_ticks[0].recall.packet.packet_digest
    }));
    assert!(!outcome.batch.routing.authority.grants_any());
    assert!(!outcome.pre_tick_plan.production_activation_allowed);
}

#[test]
fn checked_record_recall_rechecks_support_after_record_callback_revokes_it() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let support_live = std::cell::Cell::new(true);
    let mut support_checks = 0_usize;
    let mut record_checks = 0_usize;

    let rejected = crate::run_memory_meta_preselected_record_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[meta_spec(&fixture)],
        |_| {
            support_checks += 1;
            support_live.get()
        },
        |_| {
            record_checks += 1;
            support_live.set(false);
            true
        },
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta external evidence changed after records"
            )
        ))
    ));
    assert!(record_checks > 0);
    assert_eq!(support_checks, 3);
}

#[test]
fn checked_record_recall_rejects_one_revoked_record_and_discards_batch() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut record_calls = 0_usize;
    let rejected = crate::run_memory_meta_preselected_record_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[meta_spec(&fixture)],
        |_| true,
        |_| {
            record_calls += 1;
            false
        },
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta external record rejected"
            )
        ))
    ));
    assert_eq!(record_calls, 1);
}

#[test]
fn checked_record_recall_does_not_fabricate_deferred_provenance() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut deferred = meta_spec(&fixture);
    deferred.support_digest = None;
    deferred.generated_input.batches.clear();
    let mut record_calls = 0_usize;
    let outcome = crate::run_memory_meta_preselected_record_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[deferred],
        |_| true,
        |_| {
            record_calls += 1;
            true
        },
    )
    .unwrap_or_else(|error| panic!("record-checked deferred: {error:?}"));
    assert_eq!(record_calls, 0);
    assert!(outcome.batch.cell_ticks.is_empty());
    assert!(outcome.batch.routing.receipt.abstained);
}

#[test]
fn checked_pre_tick_rejects_revocation_after_retrieval_before_result_delivery() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    let mut verifications = 0_usize;

    let revoked = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[meta_spec(&fixture), second],
        |_| {
            verifications += 1;
            // Both Cells passed initial ledger admission. During their ticks,
            // a support is revoked; the second-phase check must reject.
            verifications < 4
        },
    );
    assert!(matches!(
        revoked,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta external evidence changed"
            )
        ))
    ));
    assert_eq!(verifications, 4);
}

#[test]
fn checked_pre_tick_does_not_claim_unverified_deferred_support() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut cell = meta_spec(&fixture);
    cell.support_digest = None;
    cell.generated_input.batches.clear();
    let mut verified = 0_usize;
    let result = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[cell],
        |_| {
            verified += 1;
            true
        },
    )
    .unwrap_or_else(|error| panic!("deferred evidence-checked batch: {error:?}"));
    assert_eq!(verified, 0);
    assert!(result.pre_tick_plan.admitted_cell_ids.is_empty());
    assert_eq!(result.batch.cell_ticks.len(), 0);
    assert!(result.batch.routing.receipt.abstained);
}

#[test]
fn pre_tick_shadow_rejects_local_budget_overcommit_on_deferred_cell() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    // A first tick would fail due to empty generated input; the later
    // local-budget mismatch must surface before retrieval starts.
    first.generated_input.batches.clear();
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    second.relevance_ppm = 1;
    second.resource_cost_units = second.tick_input.resource_budget_units + 1;

    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta local tick budget"
            )
        ))
    ));
}

#[test]
fn shadow_generated_preflight_rejects_late_invalid_batch_before_first_recall() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    // This first Cell's generated input is independently valid, but its
    // generation vector is not the cue's: running its recall would fail.
    // The later Cell's malformed generator must be caught first instead.
    let original = &first.generated_input.batches[0].receipt;
    let receipt = crate::RetrievalGeneratorReceiptV1::new(
        original.generator,
        codex_hepta_types::Digest32::of_bytes(b"memory-meta-wrong-generator-vector"),
        original.owner_generation_digest,
        /*candidate_count*/ 0,
        crate::RetrievalSourceCompletenessV1::Exhausted,
    )
    .unwrap_or_else(|error| panic!("valid mismatched-vector receipt: {error:?}"));
    first.generated_input =
        crate::GeneratedCandidateInputV1::new(vec![crate::RetrievalGeneratorBatchV1 {
            receipt,
            candidates: Vec::new(),
        }])
        .unwrap_or_else(|error| panic!("valid mismatched-vector generator: {error:?}"));

    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    let second_id = second.manifest.cell_id.clone();
    second.generated_input.batches.clear();

    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Tick {
            cell_id,
            source: crate::MemoryCellRuntimeErrorV1::Retrieval(
                crate::GeneratorErrorV1::InvalidGeneratorCount
            ),
        }) if cell_id == second_id
    ));
}

#[test]
fn checked_pre_tick_rejects_late_invalid_generator_before_ledger_callback() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    let invalid_cell_id = second.manifest.cell_id.clone();
    second.generated_input.batches.clear();

    let mut verifier_calls = 0_usize;
    let rejected = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
        |_| {
            verifier_calls += 1;
            true
        },
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Tick {
            cell_id,
            source: crate::MemoryCellRuntimeErrorV1::Retrieval(
                crate::GeneratorErrorV1::InvalidGeneratorCount
            ),
        }) if cell_id == invalid_cell_id
    ));
    assert_eq!(verifier_calls, 0);
}

#[test]
fn checked_pre_tick_rejects_late_generation_mismatch_before_ledger_callback() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    let invalid_cell_id = second.manifest.cell_id.clone();
    let original = &second.generated_input.batches[0].receipt;
    let receipt = crate::RetrievalGeneratorReceiptV1::new(
        original.generator,
        Digest32::of_bytes(b"memory-meta-late-wrong-generator-vector"),
        original.owner_generation_digest,
        /*candidate_count*/ 0,
        crate::RetrievalSourceCompletenessV1::Exhausted,
    )
    .unwrap_or_else(|error| panic!("valid mismatched generation receipt: {error:?}"));
    second.generated_input =
        crate::GeneratedCandidateInputV1::new(vec![crate::RetrievalGeneratorBatchV1 {
            receipt,
            candidates: Vec::new(),
        }])
        .unwrap_or_else(|error| panic!("valid mismatched generation input: {error:?}"));
    let mut verifier_calls = 0_usize;
    let rejected = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
        |_| {
            verifier_calls += 1;
            true
        },
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Tick {
            cell_id,
            source: crate::MemoryCellRuntimeErrorV1::Retrieval(
                crate::GeneratorErrorV1::GenerationVectorMismatch
            ),
        }) if cell_id == invalid_cell_id
    ));
    assert_eq!(verifier_calls, 0);
}

#[test]
fn checked_pre_tick_rejects_late_channel_mismatch_before_ledger_callback() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let first = meta_spec(&fixture);
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    let invalid_cell_id = second.manifest.cell_id.clone();
    let receipt = crate::RetrievalGeneratorReceiptV1::new(
        crate::RetrievalGeneratorOwnerV1::CognitiveEntity,
        fixture.cue.snapshot_key.vector_digest,
        Digest32::of_bytes(b"memory-meta-entity-owner-generation"),
        /*candidate_count*/ 0,
        crate::RetrievalSourceCompletenessV1::Exhausted,
    )
    .unwrap_or_else(|error| panic!("valid mismatched channel receipt: {error:?}"));
    second.generated_input =
        crate::GeneratedCandidateInputV1::new(vec![crate::RetrievalGeneratorBatchV1 {
            receipt,
            candidates: Vec::new(),
        }])
        .unwrap_or_else(|error| panic!("valid mismatched channel input: {error:?}"));
    let mut verifier_calls = 0_usize;
    let rejected = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
        |_| {
            verifier_calls += 1;
            true
        },
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Tick {
            cell_id,
            source: crate::MemoryCellRuntimeErrorV1::Retrieval(
                crate::GeneratorErrorV1::MissingGeneratorForChannel(
                    crate::RetrievalChannelV1::Lexical
                )
            ),
        }) if cell_id == invalid_cell_id
    ));
    assert_eq!(verifier_calls, 0);
}

#[test]
fn full_meta_batch_rejects_late_forged_cue_before_first_generator() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    // This would fail as a Tick if the first Cell started retrieval.
    first.generated_input.batches.clear();

    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    second.tick_input.cue_digest = digest("forged-late-cue");

    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta pre-tick cue or objective"
            )
        ))
    ));
}

#[test]
fn empty_meta_batch_fails_closed_for_invalid_cue_and_retrieval_policy() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut bad_cue = fixture.cue.clone();
    bad_cue.objective_digest = Digest32::ZERO;

    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &bad_cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Invalid("memory meta shared cue")
        ))
    ));

    let mut bad_policy = fixture.policy.clone();
    bad_policy.maximum_results = 0;
    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &bad_policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Invalid(
                "memory meta retrieval policy"
            )
        ))
    ));
}

#[test]
fn empty_pre_tick_commitment_binds_the_actual_cue() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let original = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.snapshot,
        &[],
    )
    .unwrap_or_else(|error| panic!("original empty plan: {error:?}"));

    let mut changed_cue = fixture.cue.clone();
    changed_cue.cue_profile_digest = Digest32::of_bytes(b"changed-cue-profile");
    let changed = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &meta_policy(&fixture),
        &changed_cue,
        &fixture.snapshot,
        &[],
    )
    .unwrap_or_else(|error| panic!("changed empty plan: {error:?}"));

    assert!(original.admitted_cell_ids.is_empty());
    assert!(changed.admitted_cell_ids.is_empty());
    assert_ne!(
        original.admission_input_digest,
        changed.admission_input_digest
    );
    assert_ne!(
        original.admission_plan_digest,
        changed.admission_plan_digest
    );
}

#[test]
fn shadow_admission_rejects_per_cell_overbudget_before_first_tick() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let mut first = meta_spec(&fixture);
    // An actual first tick would reject this incomplete generated input.
    first.generated_input.batches.clear();

    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.manifest.role = MemoryCellRoleV1::Semantic;
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    second.tick_input.resource_budget_units = 10;
    // The claimed reservation is 20, which exceeds the Cell-local ceiling.
    assert!(second.resource_cost_units > second.tick_input.resource_budget_units);

    let rejected = crate::run_memory_meta_batch_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first.clone(), second.clone()],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta local tick budget"
            )
        ))
    ));

    let rejected = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &meta_policy(&fixture),
        &fixture.cue,
        &fixture.snapshot,
        &[first, second],
    );
    assert!(matches!(
        rejected,
        Err(crate::MemoryMetaBatchErrorV1::Contract(
            codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                "memory meta local tick budget"
            )
        ))
    ));
}

#[test]
fn whole_batch_structure_precedes_an_earlier_cell_cue_error() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let policy = meta_policy(&fixture);
    let mut first = meta_spec(&fixture);
    first.tick_input.cue_digest = digest("forged-early-cue");
    first.generated_input.batches.clear();
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    second.tick_input.logical_sequence = 0;

    let full = crate::run_memory_meta_batch_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first.clone(), second.clone()],
    );
    let plan = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.snapshot,
        &[first.clone(), second.clone()],
    );
    let mut verifier_calls = 0;
    let checked = crate::run_memory_meta_preselected_evidence_checked_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first, second],
        |_| {
            verifier_calls += 1;
            true
        },
    );
    for outcome in [full.map(|_| ()), plan.map(|_| ()), checked.map(|_| ())] {
        assert!(matches!(
            outcome,
            Err(crate::MemoryMetaBatchErrorV1::Contract(
                codex_hepta_cognitive_types::hnmf::HnmfContractError::ZeroValue("logicalSequence")
            ))
        ));
    }
    assert!(verifier_calls == 0);
}

#[test]
fn parent_forest_structure_precedes_an_earlier_cell_cue_error() {
    let fixture = shadow_fixture(/*with_candidate*/ true);
    let policy = meta_policy(&fixture);
    let mut first = meta_spec(&fixture);
    first.tick_input.cue_digest = digest("forged-early-cue");
    first.generated_input.batches.clear();
    let mut second = meta_spec(&fixture);
    second.manifest.cell_id = id("memory-cell:semantic:2");
    second.tick_input.cell_id = second.manifest.cell_id.clone();
    first.manifest.parent_cell_id = Some(second.manifest.cell_id.clone());
    second.manifest.parent_cell_id = Some(first.manifest.cell_id.clone());

    let full = crate::run_memory_meta_batch_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.policy,
        &fixture.snapshot,
        &fixture.dynamics,
        &[first.clone(), second.clone()],
    );
    let plan = crate::plan_memory_meta_pre_ticks_shadow_v1(
        &policy,
        &fixture.cue,
        &fixture.snapshot,
        &[first, second],
    );
    for outcome in [full.map(|_| ()), plan.map(|_| ())] {
        assert!(matches!(
            outcome,
            Err(crate::MemoryMetaBatchErrorV1::Contract(
                codex_hepta_cognitive_types::hnmf::HnmfContractError::Conflict(
                    "memory meta parent cycle"
                )
            ))
        ));
    }
}
