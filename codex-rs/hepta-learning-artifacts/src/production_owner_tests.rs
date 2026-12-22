use std::sync::Arc;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkV1;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use crate::ArtifactRegistry;

use super::*;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;

#[derive(Debug, Default)]
struct CapturedOwnerMetrics(std::sync::Mutex<Vec<PhaseMetricEventV1>>);

impl PhaseMetricSinkV1 for CapturedOwnerMetrics {
    fn healthy(&self) -> bool {
        true
    }
    fn flush(&self) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        Ok(())
    }
    fn record(
        &self,
        event: PhaseMetricEventV1,
    ) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        self.0.lock().unwrap().push(event);
        Ok(())
    }
}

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
    let metric_sink = Arc::new(CapturedOwnerMetrics::default());
    let owner = ArtifactCasOwnerV1::new(id("artifact.owner"), key.clone())
        .expect("owner")
        .with_metrics_sink(metric_sink.clone());
    assert!(owner.production_metrics_ready());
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
    let metrics = owner.latency_observations();
    assert_eq!(metrics.cas.observations, 2);
    assert_eq!(metrics.cas.failures, 0);
    assert_eq!(metrics.signature.observations, 3);
    assert_eq!(metrics.signature.failures, 0);
    let captured = metric_sink.0.lock().unwrap();
    assert_eq!(captured.len(), 5);
    assert_eq!(
        captured
            .iter()
            .filter(|e| e.phase == PhaseMetricKindV1::Cas)
            .count(),
        2
    );
    assert_eq!(
        captured
            .iter()
            .filter(|e| e.phase == PhaseMetricKindV1::Signature)
            .count(),
        3
    );
    assert!(captured.iter().all(|e| e.succeeded));
    drop(captured);
    assert!(owner.flush_production_metrics());
    std::fs::remove_dir_all(root_path).expect("cleanup");
}

#[test]
fn rejected_first_commit_does_not_create_a_ghost_cell() {
    let key = SigningKey::from_bytes(&[57; 32]);
    let cell = id("cell.never-committed");
    let mut owner = StateCheckpointOwnerV1::new(id("state.owner.ghost"), key).expect("owner");
    assert_eq!(
        owner.commit(
            id("operation.rejected"),
            cell.clone(),
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::of_bytes(b"missing-parent"),
            b"state".to_vec(),
            None,
            None,
        ),
        Err(ProductionOwnerError::StateConflict(cell.clone()))
    );
    assert!(owner.snapshot().entries.is_empty());
    assert!(owner.snapshot().active_heads.is_empty());
    assert_eq!(
        owner.tombstone(
            cell.clone(),
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"reason"),
        ),
        Err(ProductionOwnerError::StateNotFound(cell))
    );
}

#[test]
fn idempotent_state_operation_cannot_change_attestation_or_predecessor() {
    let key = SigningKey::from_bytes(&[53; 32]);
    let mut owner =
        StateCheckpointOwnerV1::new(id("state.owner.idempotent"), key).expect("owner");
    let cell = id("cell.idempotent");
    let operation = id("operation.idempotent");
    let generation = Generation::new(1).expect("generation");
    let schema = Digest32::of_bytes(b"schema");
    let host = Some(Digest32::of_bytes(b"host.one"));
    let observer = Some(Digest32::of_bytes(b"observer.one"));
    let first = owner
        .commit(
            operation.clone(),
            cell.clone(),
            generation,
            schema,
            Digest32::ZERO,
            b"state".to_vec(),
            host,
            observer,
        )
        .expect("first commit");
    assert_eq!(
        owner
            .commit(
                operation.clone(),
                cell.clone(),
                generation,
                schema,
                Digest32::ZERO,
                b"state".to_vec(),
                host,
                observer,
            )
            .expect("identical retry"),
        first
    );
    for (predecessor, new_host, new_observer) in [
        (Digest32::of_bytes(b"foreign"), host, observer),
        (
            Digest32::ZERO,
            Some(Digest32::of_bytes(b"host.other")),
            observer,
        ),
        (
            Digest32::ZERO,
            host,
            Some(Digest32::of_bytes(b"observer.other")),
        ),
    ] {
        assert_eq!(
            owner.commit(
                operation.clone(),
                cell.clone(),
                generation,
                schema,
                predecessor,
                b"state".to_vec(),
                new_host,
                new_observer,
            ),
            Err(ProductionOwnerError::StateConflict(cell.clone()))
        );
    }
}

#[test]
fn serving_reload_requires_current_state_and_current_generation() {
    let key = SigningKey::from_bytes(&[58; 32]);
    let cell = id("cell.active-only");
    let schema = Digest32::of_bytes(b"schema");
    let gen1 = Generation::new(1).expect("generation");
    let gen2 = Generation::new(2).expect("generation");
    let mut owner =
        StateCheckpointOwnerV1::new(id("state.owner.active-only"), key).expect("owner");
    let first = owner
        .commit(
            id("operation.active.1"),
            cell.clone(),
            gen1,
            schema,
            Digest32::ZERO,
            b"first".to_vec(),
            None,
            None,
        )
        .expect("first");
    let second = owner
        .commit(
            id("operation.active.2"),
            cell.clone(),
            gen1,
            schema,
            first.state_digest,
            b"second".to_vec(),
            None,
            None,
        )
        .expect("second");
    assert_eq!(
        owner.reload_active(&cell, &second).expect("current"),
        b"second"
    );
    assert_eq!(
        owner.reload_active(&cell, &first),
        Err(ProductionOwnerError::StateConflict(cell.clone()))
    );
    owner.rollback(&cell, &first).expect("rollback");
    assert_eq!(
        owner.reload_active(&cell, &first).expect("rollback head"),
        b"first"
    );
    let third = owner
        .commit(
            id("operation.active.3"),
            cell.clone(),
            gen2,
            schema,
            first.state_digest,
            b"first".to_vec(),
            None,
            None,
        )
        .expect("same bytes next generation");
    assert_eq!(
        owner.reload_active(&cell, &third).expect("latest gen"),
        b"first"
    );
    assert_eq!(
        owner.reload_active(&cell, &first),
        Err(ProductionOwnerError::StateConflict(cell))
    );
}

#[test]
fn byte_identical_state_cannot_downgrade_the_signed_generation() {
    let key = SigningKey::from_bytes(&[56; 32]);
    let owner_id = id("state.owner.generation-fence");
    let cell = id("cell.generation-fence");
    let schema = Digest32::of_bytes(b"schema");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let gen1 = Generation::new(1).expect("generation");
    let gen2 = Generation::new(2).expect("generation");
    let first = owner
        .commit(
            id("operation.generation.1"),
            cell.clone(),
            gen1,
            schema,
            Digest32::ZERO,
            b"unchanged".to_vec(),
            None,
            None,
        )
        .expect("first");
    let second = owner
        .commit(
            id("operation.generation.2"),
            cell.clone(),
            gen2,
            schema,
            first.state_digest,
            b"unchanged".to_vec(),
            None,
            None,
        )
        .expect("second");
    assert_eq!(second.state_digest, first.state_digest);
    owner
        .rollback(&cell, &first)
        .expect("rollback to old state");
    assert_eq!(
        owner.commit(
            id("operation.generation.downgrade"),
            cell.clone(),
            gen1,
            schema,
            first.state_digest,
            b"changed".to_vec(),
            None,
            None,
        ),
        Err(ProductionOwnerError::StateConflict(cell.clone()))
    );
    owner
        .commit(
            id("operation.generation.3"),
            cell.clone(),
            gen2,
            schema,
            first.state_digest,
            b"changed".to_vec(),
            None,
            None,
        )
        .expect("current generation");
    StateCheckpointOwnerV1::from_snapshot(owner.snapshot(), owner_id, key)
        .expect("signed generation monotonicity survives reopen");
}

#[test]
fn tombstone_rejects_signed_historical_reload_and_rollback_after_reopen() {
    let key = SigningKey::from_bytes(&[54; 32]);
    let owner_id = id("state.owner.terminal");
    let cell = id("cell.terminal");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let first = owner
        .commit(
            id("operation.terminal"),
            cell.clone(),
            Generation::new(2).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::ZERO,
            b"state".to_vec(),
            None,
            None,
        )
        .expect("first commit");
    assert!(matches!(
        owner.tombstone(
            cell.clone(),
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"retire")
        ),
        Err(ProductionOwnerError::StateConflict(_))
    ));
    owner
        .tombstone(
            cell.clone(),
            Generation::new(3).expect("generation"),
            Digest32::of_bytes(b"retire"),
        )
        .expect("tombstone");
    assert_eq!(
        owner.reload(&cell, &first),
        Err(ProductionOwnerError::StateTombstoned(cell.clone()))
    );
    assert_eq!(
        owner.rollback(&cell, &first),
        Err(ProductionOwnerError::StateTombstoned(cell.clone()))
    );
    let mut reopened = StateCheckpointOwnerV1::from_snapshot(owner.snapshot(), owner_id, key)
        .expect("reopen tombstoned");
    assert_eq!(
        reopened.reload(&cell, &first),
        Err(ProductionOwnerError::StateTombstoned(cell.clone()))
    );
    assert_eq!(
        reopened.rollback(&cell, &first),
        Err(ProductionOwnerError::StateTombstoned(cell))
    );
}

#[test]
fn reopen_rejects_signed_history_gap_or_duplicate_head() {
    let key = SigningKey::from_bytes(&[55; 32]);
    let owner_id = id("state.owner.chain");
    let cell = id("cell.chain");
    let schema = Digest32::of_bytes(b"schema");
    let generation = Generation::new(1).expect("generation");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let first = owner
        .commit(
            id("operation.chain.1"),
            cell.clone(),
            generation,
            schema,
            Digest32::ZERO,
            b"state.first".to_vec(),
            None,
            None,
        )
        .expect("first");
    owner
        .commit(
            id("operation.chain.2"),
            cell.clone(),
            generation,
            schema,
            first.state_digest,
            b"state.second".to_vec(),
            None,
            None,
        )
        .expect("second");
    let mut gap = owner.snapshot();
    gap.entries.remove(0);
    assert!(StateCheckpointOwnerV1::from_snapshot(gap, owner_id.clone(), key.clone()).is_err());
    let mut duplicate = owner.snapshot();
    duplicate
        .active_heads
        .push(duplicate.active_heads[0].clone());
    assert!(
        StateCheckpointOwnerV1::from_snapshot(duplicate, owner_id.clone(), key.clone())
            .is_err()
    );
    let mut reordered = owner.snapshot();
    reordered.entries.reverse();
    assert!(StateCheckpointOwnerV1::from_snapshot(reordered, owner_id, key).is_err());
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
    let reopened =
        StateCheckpointOwnerV1::from_snapshot(snapshot, id("state.owner"), key.clone())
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
