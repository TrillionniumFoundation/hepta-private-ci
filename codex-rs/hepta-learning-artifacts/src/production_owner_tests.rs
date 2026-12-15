use super::*;
use crate::CellDefinitionOwnerV1;
use crate::DefinitionPublicationDispositionV1;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn definition(generation: u64) -> CellDefinitionV2 {
    let digest = Digest32::of_bytes(&[generation as u8]);
    CellDefinitionV2 {
        cell_id: id("cell.owner"),
        generation: Generation::new(generation).expect("generation"),
        scope_digest: digest,
        lineage_digest: Digest32::of_bytes(b"lineage"),
        role: CellRoleV1::Representation,
        capability_profile: CellCapabilityProfileV1 {
            role: CellRoleV1::Representation,
            observation_schema_digest: digest,
            output_schema_digest: digest,
            state_schema_digest: digest,
            input_port_digest: digest,
            output_port_digest: digest,
            termination_port_digest: digest,
            owner_module: id("hepta.neuron"),
            persistence_class: CellPersistenceClassV1::Checkpointed,
            update_mode: CellUpdateModeV1::InferenceOnly,
            fallback_role: None,
            objective_digest: digest,
            resource_budget_digest: digest,
            evaluation_profile_digest: digest,
            authority: AuthorityPosture::DENY_ALL,
        },
        parameter_bundle_digest: digest,
        state_schema_digest: digest,
        port_abi_digest: digest,
        owner_module: id("hepta.neuron"),
        objective_digest: digest,
        fallback_role: None,
        evidence_owner: id("observer.owner"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn definition_publication_is_monotonic_and_replayable() {
    let mut owner = CellDefinitionOwnerV1::new();
    let first = owner.publish(definition(1)).expect("publish");
    assert_eq!(
        first.disposition,
        DefinitionPublicationDispositionV1::Appended
    );
    let replay = owner.publish(definition(1)).expect("replay");
    assert_eq!(
        replay.disposition,
        DefinitionPublicationDispositionV1::IdempotentReplay
    );
    owner.publish(definition(2)).expect("successor");
    let restored = CellDefinitionOwnerV1::from_snapshot(owner.snapshot()).expect("reload");
    assert_eq!(
        restored.latest(&id("cell.owner")),
        owner.latest(&id("cell.owner"))
    );
}

#[test]
fn cas_write_load_and_revocation_are_fail_closed() {
    let key = SigningKey::from_bytes(&[7; 32]);
    let owner = ArtifactCasOwnerV1::new(id("artifact.owner"), key.clone()).expect("owner");
    let manifest = crate::ArtifactManifest {
        artifact_id: id("artifact.payload"),
        kind: crate::ArtifactKind::Model,
        generation: Generation::new(1).expect("generation"),
        predecessor_id: None,
        content_digest: Digest32::of_bytes(b"payload"),
        objective_digest: Digest32::of_bytes(b"objective"),
        support_digest: Digest32::of_bytes(b"support"),
        producer_id: id("producer"),
        compatibility_digest: Digest32::of_bytes(b"compat"),
        encoded_size_bytes: 7,
    };
    let mut registry = ArtifactRegistry::new();
    registry
        .append(crate::ArtifactEvent::Register {
            event_id: id("event.payload"),
            manifest,
        })
        .expect("register");
    let root_path = std::env::temp_dir().join(format!(
        "hepta-production-owner-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    ));
    std::fs::create_dir(&root_path).expect("tempdir");
    let write = owner
        .write_candidate(
            id("operation.write"),
            &root_path,
            "payload.bin",
            &registry,
            &id("artifact.payload"),
            b"payload",
            None,
            None,
        )
        .expect("write");
    write.verify(&key.verifying_key()).expect("write verify");
    assert!(write.verify_production(&key.verifying_key()).is_err());
    let file = std::fs::File::open(root_path.join("payload.bin")).expect("open");
    let (bytes, load) = owner
        .load_candidate(
            id("operation.load"),
            file,
            &registry,
            &id("artifact.payload"),
            &write,
            "payload.bin",
            Some(Digest32::of_bytes(b"host")),
            Some(Digest32::of_bytes(b"observer")),
        )
        .expect("load");
    assert_eq!(bytes, b"payload");
    load.verify(&key.verifying_key()).expect("load verify");
    load.verify_production(&key.verifying_key())
        .expect("production load verify");
    std::fs::remove_dir_all(root_path).expect("cleanup");
}

#[test]
fn state_commit_reloads_rolls_back_and_tombstones() {
    let key = SigningKey::from_bytes(&[8; 32]);
    let mut owner = StateCheckpointOwnerV1::new(id("state.owner"), key.clone()).expect("owner");
    let schema = Digest32::of_bytes(b"schema");
    let first = owner
        .commit(
            id("operation.state.1"),
            id("cell.state"),
            Generation::new(1).expect("generation"),
            schema,
            Digest32::ZERO,
            b"first".to_vec(),
            None,
            None,
        )
        .expect("commit");
    assert!(first.verify_production(&key.verifying_key()).is_err());
    let second = owner
        .commit(
            id("operation.state.2"),
            id("cell.state"),
            Generation::new(1).expect("generation"),
            schema,
            first.state_digest,
            b"second".to_vec(),
            None,
            None,
        )
        .expect("commit");
    assert_eq!(
        owner.reload(&id("cell.state"), &second).expect("reload"),
        b"second"
    );
    assert_eq!(
        owner.rollback(&id("cell.state"), &first).expect("rollback"),
        b"first"
    );
    let rolled_forward = owner
        .commit(
            id("operation.state.rolled-forward"),
            id("cell.state"),
            Generation::new(1).expect("generation"),
            schema,
            first.state_digest,
            b"rolled-forward".to_vec(),
            None,
            None,
        )
        .expect("commit after rollback");
    assert_eq!(
        owner
            .reload(&id("cell.state"), &rolled_forward)
            .expect("reload after rollback"),
        b"rolled-forward"
    );
    let snapshot = owner.snapshot();
    let tombstone = owner
        .tombstone(
            id("cell.state"),
            Generation::new(2).expect("generation"),
            Digest32::of_bytes(b"retire"),
        )
        .expect("tombstone");
    tombstone
        .verify(&key.verifying_key())
        .expect("tombstone verify");
    assert!(tombstone.verify_production(&key.verifying_key()).is_err());
    assert!(matches!(
        owner.commit(
            id("operation.state.3"),
            id("cell.state"),
            Generation::new(2).expect("generation"),
            schema,
            second.state_digest,
            b"third".to_vec(),
            None,
            None,
        ),
        Err(ProductionOwnerError::StateTombstoned(_))
    ));
    let reopened = StateCheckpointOwnerV1::from_snapshot(snapshot, id("state.owner"), key.clone())
        .expect("reopen before tombstone");
    assert_eq!(
        reopened
            .reload(&id("cell.state"), &rolled_forward)
            .expect("reload from append-only snapshot"),
        b"rolled-forward"
    );
    let tombstone_snapshot = owner.snapshot();
    let mut reopened_tombstoned =
        StateCheckpointOwnerV1::from_snapshot(tombstone_snapshot, id("state.owner"), key)
            .expect("reopen tombstone");
    assert!(matches!(
        reopened_tombstoned.commit(
            id("operation.state.after-reopen"),
            id("cell.state"),
            Generation::new(3).expect("generation"),
            schema,
            rolled_forward.state_digest,
            b"resurrection".to_vec(),
            None,
            None,
        ),
        Err(ProductionOwnerError::StateTombstoned(_))
    ));
}

#[test]
fn exact_state_replay_binds_predecessor_and_both_evidence_fields() {
    let key = SigningKey::from_bytes(&[81; 32]);
    let mut owner = StateCheckpointOwnerV1::new(id("state.replay.owner"), key).expect("owner");
    let schema = Digest32::of_bytes(b"replay-schema");
    let host = Some(Digest32::of_bytes(b"host-evidence"));
    let observer = Some(Digest32::of_bytes(b"observer-evidence"));
    let receipt = owner
        .commit(
            id("state.replay.operation"),
            id("state.replay.cell"),
            Generation::new(/*value*/ 1).expect("generation"),
            schema,
            Digest32::ZERO,
            b"same-state".to_vec(),
            host,
            observer,
        )
        .expect("original commit");
    let before = owner.snapshot();
    assert_eq!(
        owner
            .commit(
                receipt.operation_id.clone(),
                receipt.cell_id.clone(),
                receipt.generation,
                schema,
                Digest32::ZERO,
                b"same-state".to_vec(),
                host,
                observer,
            )
            .expect("exact replay"),
        receipt
    );
    for (predecessor, replay_host, replay_observer) in [
        (Digest32::of_bytes(b"other-predecessor"), host, observer),
        (
            Digest32::ZERO,
            Some(Digest32::of_bytes(b"other-host")),
            observer,
        ),
        (
            Digest32::ZERO,
            host,
            Some(Digest32::of_bytes(b"other-observer")),
        ),
        (Digest32::ZERO, None, observer),
        (Digest32::ZERO, host, None),
    ] {
        assert!(matches!(
            owner.commit(
                receipt.operation_id.clone(),
                receipt.cell_id.clone(),
                receipt.generation,
                schema,
                predecessor,
                b"same-state".to_vec(),
                replay_host,
                replay_observer,
            ),
            Err(ProductionOwnerError::StateConflict(_))
        ));
        assert_eq!(owner.snapshot(), before);
    }
}

#[test]
fn identical_active_bytes_cannot_lower_generation_before_or_after_file_reopen() {
    let key = SigningKey::from_bytes(&[82; 32]);
    let owner_id = id("state.generation.owner");
    let cell_id = id("state.generation.cell");
    let schema = Digest32::of_bytes(b"generation-schema");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let first = owner
        .commit(
            id("state.generation.first"),
            cell_id.clone(),
            Generation::new(/*value*/ 1).expect("generation"),
            schema,
            Digest32::ZERO,
            b"same-state".to_vec(),
            None,
            None,
        )
        .expect("first generation");
    let second = owner
        .commit(
            id("state.generation.second"),
            cell_id.clone(),
            Generation::new(/*value*/ 2).expect("generation"),
            schema,
            first.state_digest,
            b"same-state".to_vec(),
            None,
            None,
        )
        .expect("same payload in newer generation");
    assert_eq!(first.state_digest, second.state_digest);
    let expected = owner.snapshot();
    let directory = tempfile::tempdir().expect("private snapshot directory");
    let path = directory.path().join("state.snapshot");
    crate::DurableStateOwnerV1::persist(&path, &expected).expect("real durable snapshot");
    let mut reopened = crate::DurableStateOwnerV1::reopen(&path, owner_id.clone(), key.clone())
        .expect("authenticated file reopen");
    for handle in [&mut owner, &mut reopened] {
        handle
            .rollback(&cell_id, &first)
            .expect("content pointer rollback");
        assert!(matches!(
            handle.commit(
                id("state.generation.regression"),
                cell_id.clone(),
                first.generation,
                schema,
                first.state_digest,
                b"regressed-state".to_vec(),
                None,
                None,
            ),
            Err(ProductionOwnerError::StateConflict(_))
        ));
        assert_eq!(handle.snapshot(), expected);
    }
    let third = owner
        .commit(
            id("state.generation.third"),
            cell_id,
            second.generation,
            schema,
            second.state_digest,
            b"next-state".to_vec(),
            None,
            None,
        )
        .expect("generation floor still admits a valid successor");
    assert_eq!(third.sequence.get(), 3);

    let mut invalid_history = owner.snapshot();
    let entry = invalid_history.entries.last_mut().expect("third entry");
    entry.0.generation = first.generation;
    entry.0.receipt_digest = entry.0.content_digest();
    entry.0.signature = key.sign(&entry.0.signing_bytes()).to_bytes();
    entry
        .0
        .verify(&key.verifying_key())
        .expect("signature alone is insufficient");
    assert!(matches!(
        StateCheckpointOwnerV1::from_snapshot(invalid_history, owner_id, key),
        Err(ProductionOwnerError::InvalidReceipt)
    ));
    directory.close().expect("remove owned snapshot");
}

#[test]
fn zero_optional_evidence_never_creates_an_unverifiable_state_receipt() {
    let key = SigningKey::from_bytes(&[83; 32]);
    let mut owner =
        StateCheckpointOwnerV1::new(id("state.evidence.owner"), key.clone()).expect("owner");
    let empty = owner.snapshot();
    let schema = Digest32::of_bytes(b"evidence-schema");
    assert!(matches!(
        owner.commit(
            id("state.evidence.invalid"),
            id("state.evidence.cell"),
            Generation::new(/*value*/ 1).expect("generation"),
            schema,
            Digest32::ZERO,
            b"state".to_vec(),
            Some(Digest32::ZERO),
            None,
        ),
        Err(ProductionOwnerError::InvalidReceipt)
    ));
    assert_eq!(owner.snapshot(), empty);
    let receipt = owner
        .commit(
            id("state.evidence.valid"),
            id("state.evidence.cell"),
            Generation::new(/*value*/ 1).expect("generation"),
            schema,
            Digest32::ZERO,
            b"state".to_vec(),
            None,
            None,
        )
        .expect("valid absent optional evidence");
    receipt
        .verify(&key.verifying_key())
        .expect("receipt verifies");
    let before = owner.snapshot();
    assert!(matches!(
        owner.tombstone_with_evidence(
            receipt.cell_id.clone(),
            receipt.generation,
            Digest32::of_bytes(b"retire"),
            None,
            Some(Digest32::ZERO),
        ),
        Err(ProductionOwnerError::InvalidReceipt)
    ));
    assert_eq!(owner.snapshot(), before);
}
