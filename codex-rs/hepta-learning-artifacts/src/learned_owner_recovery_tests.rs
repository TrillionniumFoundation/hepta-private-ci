use super::tests::definition;
use super::tests::id;
use super::*;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

#[test]
fn reopen_rejects_older_definition_for_byte_identical_new_generation() {
    let mut original_definition = definition();
    original_definition.generation = Generation::new(/*value*/ 1).expect("generation");
    let mut current_definition = original_definition.clone();
    current_definition.generation = Generation::new(/*value*/ 2).expect("generation");
    let key = SigningKey::from_bytes(&[71; 32]);
    let owner_id = id("owner.learned.generation-fence");
    let mut state =
        StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("signed state owner");
    let bytes = b"byte-identical-generation-state".to_vec();
    let first = state
        .commit(
            id("operation.learned.generation.1"),
            original_definition.cell_id.clone(),
            original_definition.generation,
            original_definition.state_schema_digest,
            Digest32::ZERO,
            bytes.clone(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("first generation");
    let second = state
        .commit(
            id("operation.learned.generation.2"),
            current_definition.cell_id.clone(),
            current_definition.generation,
            current_definition.state_schema_digest,
            first.state_digest,
            bytes.clone(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("same bytes next generation");
    assert_eq!(first.state_digest, second.state_digest);
    let directory = crate::test_support::artifact_test_dir();
    let path = directory.path().join("state.snapshot");
    DurableStateOwnerV1::persist(&path, &state.snapshot()).expect("signed snapshot");
    assert!(matches!(
        DurableLearnedRoleOwnerV1::reopen(
            &path,
            original_definition,
            owner_id.clone(),
            key.clone(),
        ),
        Err(DurableLearnedRoleOwnerErrorV1::Binding(
            "checkpoint definition"
        ))
    ));
    let reopened = DurableLearnedRoleOwnerV1::reopen(&path, current_definition, owner_id, key)
        .expect("current generation reopen");
    assert_eq!(reopened.reload(&second).expect("current bytes"), bytes);
    assert!(reopened.reload(&first).is_err());
}

fn step_for(
    definition: &CellDefinitionV2,
    predecessor: Digest32,
    state_bytes: &[u8],
) -> Result<CellStepReceiptV1, String> {
    Ok(CellStepReceiptV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        scope_digest: definition.scope_digest,
        role: definition.role,
        capability_digest: definition
            .capability_digest()
            .map_err(|error| format!("invalid test capability: {error:?}"))?,
        input_frontier_digest: Digest32::of_bytes(b"actual owner input"),
        state_predecessor_digest: predecessor,
        state_successor_digest: Digest32::of_bytes(state_bytes),
        output_digest: Digest32::of_bytes(b"actual owner output"),
        uncertainty_ppm: 1,
        ood_ppm: 2,
        resource_receipt_digest: Digest32::of_bytes(b"resource receipt"),
        evidence_digest: Digest32::of_bytes(b"evidence receipt"),
        status: CellStepStatusV1::Accepted,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[test]
fn persisted_step_refuses_another_owners_confirmed_successor() -> Result<(), String> {
    let definition = definition();
    let fixture = crate::test_support::artifact_test_dir();
    let path = fixture.path().join("state.snapshot");
    let mut owner = DurableLearnedRoleOwnerV1::new(
        definition.clone(),
        id("owner.confirmed-predecessor"),
        SigningKey::from_bytes(&[73; 32]),
    )
    .expect("owner");
    let first = owner
        .seed_initial_state_persisted(
            &path,
            id("operation.initial"),
            b"confirmed original state".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("initial signed snapshot");
    let first_digest = DurableStateOwnerV1::snapshot_digest(&path)
        .expect("first snapshot")
        .expect("published");
    let original_snapshot = owner.snapshot();
    let mut stale = owner.clone();
    let next_bytes = b"confirmed current state".to_vec();
    let step = step_for(&definition, first.state_digest, &next_bytes)?;
    owner
        .commit_step_persisted(
            &path,
            id("operation.current"),
            &step,
            next_bytes,
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("current owner publishes successor");
    let confirmed = std::fs::read(&path).expect("confirmed bytes");
    let current_digest = Digest32::of_bytes(&confirmed);
    let stale_bytes = b"stale writer alternative".to_vec();
    let stale_step = step_for(&definition, first.state_digest, &stale_bytes)?;
    let refused = stale.commit_step_persisted(
        &path,
        id("operation.stale"),
        &stale_step,
        stale_bytes,
        /*host_evidence_digest*/ None,
        /*observer_evidence_digest*/ None,
    );
    assert!(matches!(
        refused,
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::PredecessorMismatch {
                expected: Some(expected),
                actual: Some(actual),
            }
        )) if expected == first_digest && actual == current_digest
    ));
    assert_eq!(stale.snapshot(), original_snapshot);
    assert!(!stale.durability_recovery_required());
    assert_eq!(std::fs::read(&path).expect("unchanged snapshot"), confirmed);
    Ok(())
}

#[test]
fn candidate_persistence_failure_fences_live_owner_and_preserves_the_original_stage()
-> Result<(), String> {
    let definition = definition();
    let key = SigningKey::from_bytes(&[74; 32]);
    let owner_id = id("owner.retained-stage");
    let fixture = crate::test_support::artifact_test_dir();
    let path = fixture.path().join("state.snapshot");
    let mut owner =
        DurableLearnedRoleOwnerV1::new(definition.clone(), owner_id.clone(), key.clone())
            .expect("owner");
    let first = owner
        .seed_initial_state_persisted(
            &path,
            id("operation.initial"),
            b"original confirmed state".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("initial snapshot");
    let before = std::fs::read(&path).expect("original bytes");
    let before_state = owner.snapshot();
    let next_bytes = b"candidate successor state".to_vec();
    let step = step_for(&definition, first.state_digest, &next_bytes)?;
    let mut candidate = owner.clone();
    candidate
        .commit_step(
            id("operation.candidate"),
            &step,
            next_bytes.clone(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("actual signed candidate");
    let candidate_digest = candidate
        .persist(fixture.path().join("candidate.snapshot"))
        .expect("independent candidate bytes");
    let retained_stage =
        path.with_extension(format!("tmp-{}-{candidate_digest}", std::process::id()));
    let original_stage_bytes = b"previous uncertain stage must remain exact";
    std::fs::write(&retained_stage, original_stage_bytes).expect("original staging file");
    let refused = owner.commit_step_persisted(
        &path,
        id("operation.candidate"),
        &step,
        next_bytes.clone(),
        /*host_evidence_digest*/ None,
        /*observer_evidence_digest*/ None,
    );
    assert!(matches!(
        refused,
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::Indeterminate {
                source,
                snapshot_digest: Some(digest),
            }
        )) if source.kind() == std::io::ErrorKind::AlreadyExists && digest == candidate_digest
    ));
    assert!(owner.durability_recovery_required());
    assert_eq!(owner.snapshot(), before_state);
    assert_eq!(std::fs::read(&path).expect("confirmed snapshot"), before);
    assert_eq!(
        std::fs::read(&retained_stage).expect("retained stage"),
        original_stage_bytes
    );
    assert!(matches!(
        owner.persist(&path),
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::RecoveryRequired
        ))
    ));
    assert!(matches!(
        owner.commit_step(
            id("operation.refused"),
            &step,
            next_bytes.clone(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        ),
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::RecoveryRequired
        ))
    ));
    assert!(matches!(
        owner.rollback(&first),
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::RecoveryRequired
        ))
    ));
    assert!(matches!(
        owner.tombstone(Digest32::of_bytes(b"refused retirement")),
        Err(DurableLearnedRoleOwnerErrorV1::Durable(
            DurableStateError::RecoveryRequired
        ))
    ));
    let mut recovered = DurableLearnedRoleOwnerV1::reopen(&path, definition, owner_id, key)
        .expect("authenticated synchronized reopen");
    assert!(!recovered.durability_recovery_required());
    assert_eq!(recovered.snapshot(), before_state);
    let committed = recovered
        .commit_step_persisted(
            &path,
            id("operation.after-recovery"),
            &step,
            next_bytes.clone(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("explicitly reopened owner may publish");
    assert_eq!(recovered.reload(&committed).expect("new state"), next_bytes);
    assert!(owner.durability_recovery_required());
    assert_eq!(
        std::fs::read(&retained_stage).expect("original stage is never adopted or removed"),
        original_stage_bytes
    );
    Ok(())
}
