use super::*;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn d(value: u8) -> Digest32 {
    Digest32::of_bytes(&[value])
}

fn definition() -> CellDefinitionV2 {
    let role = CellRoleV1::Representation;
    let generation = 1;
    let capability_profile = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: d(/*value*/ 1),
        output_schema_digest: d(/*value*/ 2),
        state_schema_digest: d(/*value*/ 3),
        input_port_digest: d(/*value*/ 4),
        output_port_digest: d(/*value*/ 5),
        termination_port_digest: d(/*value*/ 6),
        owner_module: id("hepta.rep.owner"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: d(/*value*/ 7),
        resource_budget_digest: d(/*value*/ 8),
        evaluation_profile_digest: d(/*value*/ 9),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.rep.durable"),
        generation: Generation::new(generation).expect("gen"),
        scope_digest: d(/*value*/ 10),
        lineage_digest: d(/*value*/ 11),
        role,
        capability_profile,
        parameter_bundle_digest: d(/*value*/ 12),
        state_schema_digest: d(/*value*/ 3),
        port_abi_digest: d(/*value*/ 13),
        owner_module: id("hepta.rep.owner"),
        objective_digest: d(/*value*/ 7),
        fallback_role: None,
        evidence_owner: id("learning.eval.rep"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn stale_persisted_wrapper_leaves_memory_and_newer_file_unchanged() {
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("state.snapshot");
    let definition = definition();
    let key = SigningKey::from_bytes(&[77; 32]);
    let mut owner = DurableLearnedRoleOwnerV1::new(
        definition.clone(),
        id("durable.regression.learned"),
        key,
    )
    .expect("owner");
    let genesis = owner
        .seed_initial_state_persisted(
            &path,
            id("durable.regression.genesis"),
            b"genesis".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("genesis");
    let mut stale = owner.clone();
    let memory_before = stale.snapshot();
    let state = b"successor".to_vec();
    let step = CellStepReceiptV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        scope_digest: definition.scope_digest,
        role: definition.role,
        capability_digest: definition.capability_digest().expect("capability"),
        input_frontier_digest: d(/*value*/ 20),
        state_predecessor_digest: genesis.state_digest,
        state_successor_digest: Digest32::of_bytes(&state),
        output_digest: d(/*value*/ 22),
        uncertainty_ppm: 1,
        ood_ppm: 2,
        resource_receipt_digest: d(/*value*/ 23),
        evidence_digest: d(/*value*/ 24),
        status: CellStepStatusV1::Accepted,
        authority: AuthorityPosture::DENY_ALL,
    };
    owner
        .commit_step_persisted(
            &path,
            id("durable.regression.successor"),
            &step,
            state.clone(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("successor");
    let disk_before = std::fs::read(&path).expect("disk");
    assert!(matches!(
        stale.commit_step_persisted(
            &path,
            id("durable.regression.stale"),
            &step,
            state,
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        ),
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::PredecessorMismatch { .. }
        ))
    ));
    assert!(matches!(
        stale.rollback_persisted(&path, &genesis),
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::PredecessorMismatch { .. }
        ))
    ));
    assert!(matches!(
        stale.tombstone_persisted(&path, d(/*value*/ 99)),
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::PredecessorMismatch { .. }
        ))
    ));
    assert_eq!(stale.snapshot(), memory_before);
    assert_eq!(std::fs::read(&path).expect("unchanged"), disk_before);
}
