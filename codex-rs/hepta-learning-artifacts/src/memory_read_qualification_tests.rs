use super::*;
use crate::ArtifactEvent;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::CellParameterBundleManifestV1;
use crate::StateCommitReceiptV1;
use crate::test_support::FixtureValue;
use codex_hepta_cell_roles::CellAdapterContextV1;
use codex_hepta_cell_roles::RoleQualificationFaultKindV1;
use codex_hepta_cell_roles::RoleQualificationOwnerErrorV1;
use codex_hepta_memory_retrieval::RetrievalReceipt;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).fixture("id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn definition() -> CellDefinitionV2 {
    let role = CellRoleV1::MemoryRead;
    let capability = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: digest(/*seed*/ 1),
        output_schema_digest: digest(/*seed*/ 2),
        state_schema_digest: digest(/*seed*/ 3),
        input_port_digest: digest(/*seed*/ 4),
        output_port_digest: digest(/*seed*/ 5),
        termination_port_digest: digest(/*seed*/ 6),
        owner_module: id("hepta.memory-read.owner"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: digest(/*seed*/ 7),
        resource_budget_digest: digest(/*seed*/ 8),
        evaluation_profile_digest: digest(/*seed*/ 9),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.memory-read.qualification"),
        generation: Generation::new(/*value*/ 2).fixture("generation"),
        scope_digest: digest(/*seed*/ 10),
        lineage_digest: digest(/*seed*/ 11),
        role,
        capability_profile: capability,
        parameter_bundle_digest: digest(/*seed*/ 12),
        state_schema_digest: digest(/*seed*/ 3),
        port_abi_digest: digest(/*seed*/ 13),
        owner_module: id("hepta.memory-read.owner"),
        objective_digest: digest(/*seed*/ 7),
        fallback_role: None,
        evidence_owner: id("observer.memory-read"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn manifest(definition: &CellDefinitionV2, bytes: &[u8]) -> CellParameterBundleManifestV1 {
    let mut manifest = CellParameterBundleManifestV1 {
        artifact_id: definition.cell_id.clone(),
        cell_id: definition.cell_id.clone(),
        parent_artifact_id: id("parent.memory-read"),
        generation: definition.generation,
        parent_bundle_digest: digest(/*seed*/ 20),
        child_bundle_digest: Digest32::of_bytes(bytes),
        scope_digest: definition.scope_digest,
        definition_digest: definition.content_digest().fixture("definition"),
        lineage_digest: definition.lineage_digest,
        objective_digest: definition.objective_digest,
        compatibility_digest: digest(/*seed*/ 21),
        inheritance_digest: digest(/*seed*/ 22),
        split_digest: digest(/*seed*/ 23),
        producer_id: id("producer.memory-read"),
        encoded_size_bytes: bytes.len() as u64,
        manifest_digest: Digest32::ZERO,
    };
    manifest.manifest_digest = manifest.content_digest();
    manifest
}

fn registry(manifest: &CellParameterBundleManifestV1) -> ArtifactRegistry {
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register.parent.memory-read"),
            manifest: ArtifactManifest {
                artifact_id: manifest.parent_artifact_id.clone(),
                kind: ArtifactKind::Parameters,
                generation: Generation::new(/*value*/ 1).fixture("generation"),
                predecessor_id: None,
                content_digest: manifest.parent_bundle_digest,
                objective_digest: manifest.objective_digest,
                support_digest: manifest.lineage_digest,
                producer_id: id("producer.parent.memory-read"),
                compatibility_digest: manifest.compatibility_digest,
                encoded_size_bytes: 1,
            },
        })
        .fixture("parent registry");
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register.child.memory-read"),
            manifest: manifest.as_registry_manifest(),
        })
        .fixture("child registry");
    registry
}

#[derive(Clone, Debug)]
struct FixtureExecutor {
    artifact: MemoryReadArtifactV1,
    artifact_owner: MemoryReadArtifactOwnerV1,
    state_bytes: Vec<u8>,
}

impl MemoryReadQualificationStepExecutorV1 for FixtureExecutor {
    fn execute_step(
        &mut self,
        definition: &CellDefinitionV2,
        input_frontier_digest: Digest32,
        predecessor_state_digest: Digest32,
    ) -> Result<MemoryReadQualificationExecutionV1, MemoryReadQualificationExecutorErrorV1> {
        let context = CellAdapterContextV1 {
            cell_id: definition.cell_id.clone(),
            generation: definition.generation,
            scope_digest: definition.scope_digest,
            role: CellRoleV1::MemoryRead,
            capability_digest: definition
                .capability_digest()
                .map_err(|_| MemoryReadQualificationExecutorErrorV1::Binding("capability"))?,
            input_frontier_digest,
            state_predecessor_digest: predecessor_state_digest,
            resource_receipt_digest: digest(/*seed*/ 31),
            evidence_digest: digest(/*seed*/ 32),
        };
        let retrieval = RetrievalReceipt {
            query_id: id("query.memory-read"),
            snapshot_digest: digest(/*seed*/ 34),
            receipt_digest: digest(/*seed*/ 33),
            results: Vec::new(),
            omitted_count: 0,
            authority: AuthorityPosture::DENY_ALL,
        };
        let execution = self
            .artifact_owner
            .execute(&self.artifact, &context, input_frontier_digest, &retrieval)
            .map_err(|_| MemoryReadQualificationExecutorErrorV1::Binding("adapter"))?;
        Ok(MemoryReadQualificationExecutionV1 {
            execution,
            state_bytes: self.state_bytes.clone(),
        })
    }
}

fn setup() -> (
    MemoryReadQualificationOwnerV1<FixtureExecutor>,
    std::path::PathBuf,
    StateCommitReceiptV1,
) {
    let root = crate::test_support::artifact_test_dir().keep();
    let relative = std::path::PathBuf::from("memory-read.bundle");
    let bytes = b"memory-read-opaque-bundle-v2";
    let mut definition = definition();
    definition.parameter_bundle_digest = Digest32::of_bytes(bytes);
    let manifest = manifest(&definition, bytes);
    let registry = registry(&manifest);
    let key = SigningKey::from_bytes(&[43; 32]);
    let cas_owner = ArtifactCasOwnerV1::new(id("cas.memory-read"), key.clone()).fixture("cas");
    let artifact_owner =
        MemoryReadArtifactOwnerV1::new(id("artifact.memory-read")).fixture("artifact owner");
    let materialized = artifact_owner
        .materialize_bundle(
            &cas_owner,
            id("write.memory-read"),
            &root,
            &relative,
            &registry,
            definition.clone(),
            manifest,
            bytes,
            None,
            None,
        )
        .fixture("materialized");
    let mut state_owner = DurableMemoryReadStateOwnerV1::new(
        definition.clone(),
        id("state.memory-read"),
        key.clone(),
    )
    .fixture("state owner");
    let initial = state_owner
        .seed_initial_state(
            id("genesis.memory-read"),
            b"memory-read-genesis".to_vec(),
            None,
            None,
        )
        .fixture("initial state");
    let state_path = root.join("state.snapshot");
    state_owner.persist(&state_path).fixture("state snapshot");
    let executor = FixtureExecutor {
        artifact: materialized.artifact.clone(),
        artifact_owner: artifact_owner.clone(),
        state_bytes: state_owner.reload(&initial).fixture("initial bytes"),
    };
    let owner = MemoryReadQualificationOwnerV1::new(
        definition,
        materialized.artifact,
        materialized.artifact_receipt,
        artifact_owner,
        cas_owner,
        materialized.write_receipt,
        registry,
        &root,
        relative,
        state_owner,
        state_path,
        initial.clone(),
        executor,
        None,
        None,
    )
    .fixture("qualification owner")
    .with_state_recovery_key(key)
    .fixture("existing state recovery key");
    (owner, root, initial)
}

#[test]
fn memory_read_qualification_reloads_steps_restarts_and_rolls_back() {
    let (mut owner, root, initial) = setup();
    let artifact = owner.reload_artifact().expect("artifact reload");
    assert_eq!(artifact.role, CellRoleV1::MemoryRead);
    let step = owner.step(digest(/*seed*/ 50)).expect("step");
    assert_eq!(
        owner.current_state().state_digest,
        step.state_successor_digest
    );
    let restart = owner
        .exercise_fault(RoleQualificationFaultKindV1::CheckpointRestart)
        .expect("restart");
    assert!(restart.recovered);
    let rollback = owner
        .exercise_fault(RoleQualificationFaultKindV1::Rollback)
        .expect("rollback");
    assert!(rollback.rollback_verified);
    assert_eq!(owner.current_state(), &initial);
    std::fs::remove_dir_all(root).expect("cleanup");
}

#[test]
fn memory_read_qualification_refuses_external_faults() {
    let (mut owner, root, _) = setup();
    assert_eq!(
        owner.exercise_fault(RoleQualificationFaultKindV1::PowerLossRecovery),
        Err(RoleQualificationOwnerErrorV1::FaultUnavailable)
    );
    assert_eq!(
        owner.exercise_fault(RoleQualificationFaultKindV1::RouteFence),
        Err(RoleQualificationOwnerErrorV1::FaultUnavailable)
    );
    std::fs::remove_dir_all(root).expect("cleanup");
}

#[test]
fn memory_read_qualification_preserves_state_and_reopens_exact_retry() {
    let (mut owner, root, initial) = setup();
    let artifact = owner.reload_artifact().expect("artifact reload");
    let first = owner.step(digest(/*seed*/ 60)).expect("normal retrieval");
    let committed = owner.current_state().clone();
    assert_eq!(
        artifact.origin,
        RoleQualificationEvidenceOriginV1::RepositoryQualification
    );
    assert_eq!(first.state_predecessor_digest, initial.state_digest);
    assert_eq!(first.state_successor_digest, initial.state_digest);
    assert_eq!(
        owner
            .state_owner
            .reload(&committed)
            .expect("signed state bytes"),
        b"memory-read-genesis".to_vec()
    );
    assert!(!first.authority.grants_any());

    let repeated = owner.step(digest(/*seed*/ 60)).expect("exact retry");
    assert_eq!(repeated, first);
    assert_eq!(owner.current_state(), &committed);
    let reopened = DurableMemoryReadStateOwnerV1::reopen(
        &owner.state_path,
        owner.definition.clone(),
        owner.state_owner.owner_id().clone(),
        SigningKey::from_bytes(&[43; 32]),
    )
    .expect("authenticated file reopen");
    assert_eq!(reopened.snapshot(), owner.state_owner.snapshot());
    assert_eq!(
        reopened.reload(&committed).expect("reopened exact bytes"),
        b"memory-read-genesis".to_vec()
    );
    std::fs::remove_dir_all(root).expect("cleanup");
}
