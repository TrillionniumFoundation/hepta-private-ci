use super::*;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellUpdateModeV1;
use pretty_assertions::assert_eq;

fn digest(seed: u8) -> Digest32 {
    Digest32::of_bytes(&[seed])
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn definition() -> CellDefinitionV2 {
    let role = CellRoleV1::Representation;
    let capability_profile = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: digest(/*seed*/ 1),
        output_schema_digest: digest(/*seed*/ 2),
        state_schema_digest: digest(/*seed*/ 3),
        input_port_digest: digest(/*seed*/ 4),
        output_port_digest: digest(/*seed*/ 5),
        termination_port_digest: digest(/*seed*/ 6),
        owner_module: id("hepta.representation.owner"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: digest(/*seed*/ 7),
        resource_budget_digest: digest(/*seed*/ 8),
        evaluation_profile_digest: digest(/*seed*/ 9),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.representation.1"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        scope_digest: digest(/*seed*/ 10),
        lineage_digest: digest(/*seed*/ 11),
        role,
        capability_profile,
        parameter_bundle_digest: digest(/*seed*/ 12),
        state_schema_digest: digest(/*seed*/ 3),
        port_abi_digest: digest(/*seed*/ 13),
        owner_module: id("hepta.representation.owner"),
        objective_digest: digest(/*seed*/ 7),
        fallback_role: None,
        evidence_owner: id("learning.eval.representation"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn owner() -> InMemoryCellProductionOwnerV1 {
    InMemoryCellProductionOwnerV1::new(
        definition(),
        ExternalArtifactBindingV1 {
            artifact_digest: digest(/*seed*/ 30),
            cas_receipt_digest: digest(/*seed*/ 31),
            registry_receipt_digest: digest(/*seed*/ 32),
            state_checkpoint_digest: digest(/*seed*/ 33),
            reload_receipt_digest: digest(/*seed*/ 34),
            source_owner: id("external.artifact.owner"),
            observer_evidence_digest: None,
            origin: RoleQualificationEvidenceOriginV1::RepositoryQualification,
        },
        digest(/*seed*/ 35),
    )
    .expect("owner")
}

#[test]
fn in_memory_owner_cannot_mint_target_host_measurement_origin() {
    let mut fake = owner().artifact;
    fake.origin = RoleQualificationEvidenceOriginV1::TargetHostMeasurement;
    fake.observer_evidence_digest = Some(digest(/*seed*/ 80));
    assert_eq!(
        InMemoryCellProductionOwnerV1::new(definition(), fake, digest(/*seed*/ 35)),
        Err(CellProductionOwnerErrorV1::TargetHostEvidenceUnavailable)
    );
}

#[test]
fn lifecycle_load_step_commit_replay_restart_rollback_tombstone() {
    let mut owner = owner();
    assert_eq!(owner.phase(), CellProductionPhaseV1::Unloaded);
    let load = owner.load_committed_artifact().expect("load");
    assert_eq!(owner.phase(), CellProductionPhaseV1::Ready);
    assert!(load.observer_evidence_digest.is_none());
    let step = CellProductionOwnerV1::step(&mut owner, digest(/*seed*/ 40)).expect("step");
    let commit = owner.commit_successor_state(&step).expect("commit");
    assert!(commit.committed);
    assert_eq!(owner.phase(), CellProductionPhaseV1::Ready);
    assert!(owner.replay(&step).expect("replay").matched);
    assert!(owner.recover_restart().expect("restart").recovered);
    let rollback = owner.rollback().expect("rollback");
    assert!(rollback.rolled_back);
    let retirement = owner.retire().expect("retire");
    assert!(retirement.retired);
    let tombstone = owner.tombstone().expect("tombstone");
    assert!(tombstone.tombstoned);
    assert_eq!(owner.phase(), CellProductionPhaseV1::Tombstoned);
    assert_eq!(
        owner.load_committed_artifact(),
        Err(CellProductionOwnerErrorV1::Tombstoned)
    );
}

#[test]
fn qualification_harness_can_use_concrete_owner() {
    let mut owner = owner();
    let artifact = owner.reload_artifact().expect("qualification reload");
    assert_eq!(
        artifact.origin,
        RoleQualificationEvidenceOriginV1::RepositoryQualification
    );
    let step = RoleQualificationOwnerV1::step(&mut owner, digest(/*seed*/ 41)).expect("step");
    assert_eq!(step.state_predecessor_digest, digest(/*seed*/ 35));
    let fault = owner
        .exercise_fault(RoleQualificationFaultKindV1::PowerLossRecovery)
        .expect("fault");
    assert!(fault.recovered);
    assert!(fault.no_resurrection_verified);
}

#[test]
fn tombstone_blocks_all_lifecycle_operations() {
    let mut owner = owner();
    owner.load_committed_artifact().expect("load");
    owner.retire().expect("retire");
    assert_eq!(
        owner.load_committed_artifact(),
        Err(CellProductionOwnerErrorV1::InvalidPhase(
            CellProductionPhaseV1::Retired
        ))
    );
    owner.tombstone().expect("tombstone");
    assert_eq!(
        owner.recover_restart(),
        Err(CellProductionOwnerErrorV1::Tombstoned)
    );
    assert_eq!(
        owner.tombstone(),
        Err(CellProductionOwnerErrorV1::Tombstoned)
    );
}

#[test]
fn committed_checkpoint_is_used_for_restore_and_restart_receipts() {
    let mut owner = owner();
    let load = owner.load_committed_artifact().expect("load");
    let step = CellProductionOwnerV1::step(&mut owner, digest(/*seed*/ 40)).expect("step");
    let commit = owner.commit_successor_state(&step).expect("commit");
    CellProductionOwnerV1::step(&mut owner, digest(/*seed*/ 41)).expect("uncommitted step");
    let expected = RestartRecoveryReceiptV1 {
        cell_id: commit.cell_id.clone(),
        generation: commit.generation,
        checkpoint_digest: commit.checkpoint_digest,
        artifact_reload_digest: load.content_digest(),
        recovered: true,
        authority: AuthorityPosture::DENY_ALL,
    };

    assert_eq!(
        owner
            .restore_state(commit.checkpoint_digest)
            .expect("restore committed receipt"),
        expected
    );
    assert_eq!(owner.current_state_digest, commit.successor_digest);
    assert_eq!(owner.phase(), CellProductionPhaseV1::Ready);
    assert!(owner.pending_step.is_none());
    assert_eq!(owner.recover_restart().expect("restart"), expected);
    assert_eq!(owner.recover_power_loss().expect("recover model"), expected);
}

#[test]
fn rollback_restores_the_predecessor_checkpoint_identity() {
    let mut owner = owner();
    owner.load_committed_artifact().expect("load");
    let first_step =
        CellProductionOwnerV1::step(&mut owner, digest(/*seed*/ 40)).expect("first step");
    let first_commit = owner
        .commit_successor_state(&first_step)
        .expect("first commit");
    let second_step =
        CellProductionOwnerV1::step(&mut owner, digest(/*seed*/ 41)).expect("second step");
    let second_commit = owner
        .commit_successor_state(&second_step)
        .expect("second commit");

    let rollback = owner.rollback().expect("rollback second commit");
    assert_eq!(
        rollback.restored_state_digest,
        first_commit.successor_digest
    );
    let restored = owner
        .restore_state(first_commit.checkpoint_digest)
        .expect("restore predecessor checkpoint");
    assert_eq!(restored.checkpoint_digest, first_commit.checkpoint_digest);
    assert_eq!(
        owner.recover_restart().expect("restart after rollback"),
        restored
    );
    let before = owner.clone();
    assert_eq!(
        owner.restore_state(second_commit.checkpoint_digest),
        Err(CellProductionOwnerErrorV1::Binding("state checkpoint"))
    );
    assert_eq!(owner, before);
}
