use super::*;
use crate::ArtifactEvent;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactRegistry;
use codex_hepta_cell_roles::CellRoleMetricKindV1;
use codex_hepta_cell_roles::CellRoleMetricV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellUpdateModeV1;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn definition() -> CellDefinitionV2 {
    let profile = CellCapabilityProfileV1 {
        role: CellRoleV1::MemoryRead,
        observation_schema_digest: digest(1),
        output_schema_digest: digest(2),
        state_schema_digest: digest(3),
        input_port_digest: digest(4),
        output_port_digest: digest(5),
        termination_port_digest: digest(6),
        owner_module: id("hepta-memory-retrieval::retrieve"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role: Some(CellRoleV1::Representation),
        objective_digest: digest(7),
        resource_budget_digest: digest(8),
        evaluation_profile_digest: digest(9),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.memory-read.1"),
        generation: Generation::new(2).expect("generation"),
        scope_digest: digest(10),
        lineage_digest: digest(11),
        role: CellRoleV1::MemoryRead,
        state_schema_digest: profile.state_schema_digest,
        parameter_bundle_digest: digest(12),
        port_abi_digest: digest(13),
        owner_module: profile.owner_module.clone(),
        objective_digest: profile.objective_digest,
        fallback_role: profile.fallback_role,
        evidence_owner: id("observer.memory-read"),
        capability_profile: profile,
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn manifest(definition: &CellDefinitionV2) -> CellParameterBundleManifestV1 {
    let mut value = CellParameterBundleManifestV1 {
        artifact_id: id("cell.memory-read.1"),
        cell_id: definition.cell_id.clone(),
        parent_artifact_id: id("cell.memory-read.parent"),
        generation: definition.generation,
        parent_bundle_digest: digest(20),
        child_bundle_digest: definition.parameter_bundle_digest,
        scope_digest: definition.scope_digest,
        definition_digest: definition.content_digest().expect("definition"),
        lineage_digest: definition.lineage_digest,
        objective_digest: definition.objective_digest,
        compatibility_digest: digest(21),
        inheritance_digest: digest(22),
        split_digest: digest(23),
        producer_id: id("producer.memory-read"),
        encoded_size_bytes: 128,
        manifest_digest: Digest32::ZERO,
    };
    value.manifest_digest = value.content_digest();
    value
}

fn context(definition: &CellDefinitionV2) -> CellAdapterContextV1 {
    CellAdapterContextV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        scope_digest: definition.scope_digest,
        role: CellRoleV1::MemoryRead,
        capability_digest: definition.capability_digest().expect("capability"),
        input_frontier_digest: digest(31),
        state_predecessor_digest: digest(32),
        resource_receipt_digest: digest(33),
        evidence_digest: digest(34),
    }
}

fn retrieval() -> RetrievalReceipt {
    RetrievalReceipt {
        query_id: id("query:1"),
        snapshot_digest: digest(40),
        results: Vec::new(),
        omitted_count: 0,
        receipt_digest: digest(41),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn artifact() -> (MemoryReadArtifactV1, MemoryReadArtifactReceiptV1) {
    MemoryReadArtifactOwnerV1::new(id("owner.memory-read"))
        .expect("owner")
        .bind(definition(), manifest(&definition()), digest(50))
        .expect("artifact")
}

#[test]
fn artifact_binds_definition_manifest_and_lab_provenance() {
    let (artifact, receipt) = artifact();
    artifact.validate().expect("valid artifact");
    receipt.validate_against(&artifact).expect("valid receipt");
    assert_eq!(artifact.definition.role, CellRoleV1::MemoryRead);
    assert!(!artifact.artifact_digest.is_zero());
}

#[test]
fn registered_binding_requires_exact_registry_projection() {
    let definition = definition();
    let parameter_manifest = manifest(&definition);
    let parent_id = parameter_manifest.parent_artifact_id.clone();
    let parent = ArtifactManifest {
        artifact_id: parent_id,
        kind: ArtifactKind::Parameters,
        generation: Generation::new(1).expect("generation"),
        predecessor_id: None,
        content_digest: parameter_manifest.parent_bundle_digest,
        objective_digest: parameter_manifest.objective_digest,
        support_digest: definition.lineage_digest,
        producer_id: id("producer.memory-read-parent"),
        compatibility_digest: parameter_manifest.compatibility_digest,
        encoded_size_bytes: 128,
    };
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("event.memory-read-parent"),
            manifest: parent,
        })
        .expect("parent");
    registry
        .append(ArtifactEvent::Register {
            event_id: id("event.memory-read-child"),
            manifest: parameter_manifest.as_registry_manifest(),
        })
        .expect("child");
    let owner = MemoryReadArtifactOwnerV1::new(id("owner.memory-read")).expect("owner");
    let (bound, _) = owner
        .bind_registered(&registry, definition, parameter_manifest, digest(51))
        .expect("registered artifact");
    assert!(registry.is_eligible(&bound.definition.cell_id));
}

#[test]
fn execution_is_replayable_and_role_authority_free() {
    let (artifact, _) = artifact();
    let owner = MemoryReadArtifactOwnerV1::new(id("owner.memory-read")).expect("owner");
    let execution = owner
        .execute(
            &artifact,
            &context(&artifact.definition),
            digest(60),
            &retrieval(),
        )
        .expect("execution");
    execution
        .receipt
        .validate_against(&artifact)
        .expect("receipt");
    assert_eq!(
        execution.role_step.receipt.authority,
        AuthorityPosture::DENY_ALL
    );
    assert_eq!(execution.result.result_count, 0);
    assert_eq!(
        execution.receipt.replay_digest,
        execution.receipt.content_digest()
    );
    owner
        .replay(
            &artifact,
            &context(&artifact.definition),
            digest(60),
            &retrieval(),
            &execution.receipt,
        )
        .expect("deterministic replay");
}

#[test]
fn durable_state_owner_reopens_rolls_back_and_tombstones_memory_read() {
    let definition = definition();
    let (artifact, _) = artifact();
    let key = SigningKey::from_bytes(&[61; 32]);
    let owner_id = id("owner.memory-read.state");
    let mut state_owner =
        DurableMemoryReadStateOwnerV1::new(definition.clone(), owner_id.clone(), key.clone())
            .expect("state owner");
    let initial = state_owner
        .seed_initial_state(
            id("memory-read.state.initial"),
            b"initial-state".to_vec(),
            None,
            None,
        )
        .expect("initial state");
    let mut execution_context = context(&definition);
    execution_context.state_predecessor_digest = initial.state_digest;
    let execution = MemoryReadArtifactOwnerV1::new(id("owner.memory-read"))
        .expect("artifact owner")
        .execute(&artifact, &execution_context, digest(60), &retrieval())
        .expect("execution");
    assert_eq!(
        execution.role_step.receipt.state_successor_digest,
        initial.state_digest
    );
    let directory =
        std::env::temp_dir().join(format!("hepta-memory-read-state-{}", std::process::id()));
    std::fs::create_dir_all(&directory).expect("directory");
    let path = directory.join("state.snapshot");
    let successor = state_owner
        .commit_execution_persisted(
            &path,
            id("memory-read.state.successor"),
            &execution,
            b"initial-state".to_vec(),
            None,
            None,
        )
        .expect("successor");
    let mut reopened =
        DurableMemoryReadStateOwnerV1::reopen(&path, definition, owner_id, key).expect("reopen");
    assert_eq!(
        reopened.reload(&successor).expect("reload"),
        b"initial-state"
    );
    reopened
        .rollback_persisted(&path, &initial)
        .expect("rollback");
    reopened
        .tombstone_persisted(&path, digest(62))
        .expect("tombstone");
    std::fs::remove_dir_all(directory).expect("cleanup");
}

#[test]
fn evaluation_joins_profile_and_rejects_self_evaluation() {
    let (artifact, _) = artifact();
    let profile = CellRoleMetricProfileV1::standard_for_role(
        CellRoleV1::MemoryRead,
        digest(70),
        digest(71),
        digest(72),
        digest(73),
    );
    let metrics = CellRoleMetricReceiptV1 {
        cell_id: artifact.definition.cell_id.clone(),
        generation: artifact.definition.generation,
        role: CellRoleV1::MemoryRead,
        proposer_id: id("proposal.memory-read"),
        evaluator_id: id("observer.memory-read"),
        profile_digest: profile.content_digest().expect("profile"),
        baseline_digest: profile.no_change_baseline_digest,
        evaluation_window_digest: profile.future_window_digest,
        metrics: CellRoleMetricKindV1::standard_for_role(CellRoleV1::MemoryRead)
            .iter()
            .enumerate()
            .map(|(index, kind)| CellRoleMetricV1 {
                kind: *kind,
                unit: kind.unit(),
                value: 900_000,
                sample_count: 10,
                observation_digest: digest(80 + index as u8),
            })
            .collect(),
        evidence_digest: digest(90),
        authority: AuthorityPosture::DENY_ALL,
    };
    let owner = MemoryReadEvaluationOwnerV1::new(id("observer.memory-read")).expect("owner");
    let receipt = owner
        .record(&artifact, &profile, &metrics)
        .expect("evaluation");
    receipt
        .validate_against(&artifact, &profile, &metrics)
        .expect("replay");
    assert_eq!(receipt.baseline_digest, digest(71));
    assert!(receipt.receipt_digest != Digest32::ZERO);

    for substituted_binding in 0..3 {
        let mut other_metrics = metrics.clone();
        if substituted_binding == 0 {
            other_metrics.cell_id = id("cell.memory-read.other");
        } else if substituted_binding == 1 {
            other_metrics.generation = Generation::new(3).expect("other generation");
        } else {
            other_metrics.evidence_digest = digest(91);
        }
        other_metrics
            .validate_structure_against(&profile)
            .expect("individually well-formed substituted metrics");
        let mut resealed = receipt.clone();
        resealed.metric_receipt_digest = other_metrics.content_digest(&profile).expect("metrics");
        resealed.receipt_digest = resealed.content_digest();
        assert_eq!(
            resealed.validate_against(&artifact, &profile, &other_metrics),
            Err(MemoryReadOwnerErrorV1::EvaluationBinding)
        );
    }

    let mut self_evaluation = metrics;
    self_evaluation.evaluator_id = self_evaluation.proposer_id.clone();
    assert!(owner.record(&artifact, &profile, &self_evaluation).is_err());
}

#[test]
fn replayed_step_remains_bound_to_the_artifact_capability() {
    let (artifact, _) = artifact();
    let owner = MemoryReadArtifactOwnerV1::new(id("owner.memory-read.capability")).expect("owner");
    let execution = owner
        .execute(
            &artifact,
            &context(&artifact.definition),
            digest(60),
            &retrieval(),
        )
        .expect("real adapter execution");
    execution
        .receipt
        .validate_against(&artifact)
        .expect("original receipt");
    let mut resealed = execution.receipt;
    resealed.cell_step_receipt.capability_digest = digest(92);
    resealed
        .cell_step_receipt
        .validate()
        .expect("structurally valid step");
    resealed.replay_digest = resealed.content_digest();
    assert_eq!(
        resealed.validate_against(&artifact),
        Err(MemoryReadOwnerErrorV1::StepBinding)
    );
}
