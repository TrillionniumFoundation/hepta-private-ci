use super::*;
use crate::ArtifactEvent;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::CellParameterBundleManifestV1;
use crate::TypedRoleArtifactEvidenceV1;
use crate::TypedRoleArtifactOwnerV1;
use crate::test_support::FixtureValue;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Generation;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn id(value: &str) -> StableId {
    StableId::new(value).fixture("stable id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn definition() -> CellDefinitionV2 {
    let role = CellRoleV1::Representation;
    let owner = id("hepta.rep.owner");
    let profile = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: digest(/*seed*/ 1),
        output_schema_digest: digest(/*seed*/ 2),
        state_schema_digest: digest(/*seed*/ 3),
        input_port_digest: digest(/*seed*/ 4),
        output_port_digest: digest(/*seed*/ 5),
        termination_port_digest: digest(/*seed*/ 6),
        owner_module: owner.clone(),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role: Some(CellRoleV1::MemoryRead),
        objective_digest: digest(/*seed*/ 7),
        resource_budget_digest: digest(/*seed*/ 8),
        evaluation_profile_digest: digest(/*seed*/ 9),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.qualification.rep"),
        generation: Generation::new(/*value*/ 2).fixture("generation"),
        scope_digest: digest(/*seed*/ 10),
        lineage_digest: digest(/*seed*/ 11),
        role,
        capability_profile: profile.clone(),
        parameter_bundle_digest: digest(/*seed*/ 12),
        state_schema_digest: profile.state_schema_digest,
        port_abi_digest: digest(/*seed*/ 13),
        owner_module: owner,
        objective_digest: profile.objective_digest,
        fallback_role: profile.fallback_role,
        evidence_owner: id("observer.rep"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn parameter_manifest(
    definition: &CellDefinitionV2,
    bytes: &[u8],
) -> CellParameterBundleManifestV1 {
    let mut manifest = CellParameterBundleManifestV1 {
        artifact_id: definition.cell_id.clone(),
        cell_id: definition.cell_id.clone(),
        parent_artifact_id: id("parent.rep.parameters"),
        generation: definition.generation,
        parent_bundle_digest: digest(/*seed*/ 20),
        child_bundle_digest: Digest32::of_bytes(bytes),
        scope_digest: definition.scope_digest,
        definition_digest: definition.content_digest().fixture("definition digest"),
        lineage_digest: definition.lineage_digest,
        objective_digest: definition.objective_digest,
        compatibility_digest: digest(/*seed*/ 21),
        inheritance_digest: digest(/*seed*/ 22),
        split_digest: digest(/*seed*/ 23),
        producer_id: id("producer.rep"),
        encoded_size_bytes: bytes.len() as u64,
        manifest_digest: Digest32::ZERO,
    };
    manifest.manifest_digest = manifest.content_digest();
    manifest
}

#[derive(Clone, Debug)]
struct FixtureExecutor;

impl RoleQualificationStepExecutorV1 for FixtureExecutor {
    fn execute_step(
        &mut self,
        definition: &CellDefinitionV2,
        input_frontier_digest: Digest32,
        predecessor_state_digest: Digest32,
    ) -> Result<RoleQualificationExecutionV1, RoleQualificationExecutorErrorV1> {
        let mut state_bytes = b"representation-successor-v1".to_vec();
        state_bytes.extend_from_slice(input_frontier_digest.as_array());
        state_bytes.extend_from_slice(predecessor_state_digest.as_array());
        let step = CellStepReceiptV1 {
            cell_id: definition.cell_id.clone(),
            generation: definition.generation,
            scope_digest: definition.scope_digest,
            role: definition.role,
            capability_digest: definition
                .capability_digest()
                .map_err(|_| RoleQualificationExecutorErrorV1::Binding("capability"))?,
            input_frontier_digest,
            state_predecessor_digest: predecessor_state_digest,
            state_successor_digest: Digest32::of_bytes(&state_bytes),
            output_digest: digest(/*seed*/ 30),
            uncertainty_ppm: 1,
            ood_ppm: 2,
            resource_receipt_digest: digest(/*seed*/ 31),
            evidence_digest: digest(/*seed*/ 32),
            status: CellStepStatusV1::Accepted,
            authority: AuthorityPosture::DENY_ALL,
        };
        Ok(RoleQualificationExecutionV1 { step, state_bytes })
    }
}

fn setup() -> (
    ProductionRoleQualificationOwnerV1<FixtureExecutor>,
    tempfile::TempDir,
) {
    setup_for_definition(definition())
}

fn setup_for_definition(
    mut definition: CellDefinitionV2,
) -> (
    ProductionRoleQualificationOwnerV1<FixtureExecutor>,
    tempfile::TempDir,
) {
    let fixture = crate::test_support::artifact_test_dir();
    let root = fixture.path().to_path_buf();
    let artifact_relative = std::path::PathBuf::from("representation.bundle");
    let bytes = b"representation-parameter-bundle-v1";
    definition.parameter_bundle_digest = Digest32::of_bytes(bytes);
    let manifest = parameter_manifest(&definition, bytes);

    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register.parent.rep"),
            manifest: ArtifactManifest {
                artifact_id: manifest.parent_artifact_id.clone(),
                kind: ArtifactKind::Parameters,
                generation: Generation::new(/*value*/ 1).fixture("generation"),
                predecessor_id: None,
                content_digest: manifest.parent_bundle_digest,
                objective_digest: manifest.objective_digest,
                support_digest: manifest.lineage_digest,
                producer_id: id("producer.parent.rep"),
                compatibility_digest: manifest.compatibility_digest,
                encoded_size_bytes: 1,
            },
        })
        .fixture("parent registry");
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register.child.rep"),
            manifest: manifest.as_registry_manifest(),
        })
        .fixture("child registry");

    let key = SigningKey::from_bytes(&[41; 32]);
    let artifact_owner = ArtifactCasOwnerV1::new(id("cas.owner.rep"), key.clone()).fixture("CAS");
    let artifact_write = artifact_owner
        .write_candidate(
            id("write.rep"),
            &root,
            &artifact_relative,
            &registry,
            &manifest.artifact_id,
            bytes,
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .fixture("write artifact");
    let artifact_file = std::fs::File::open(root.join(&artifact_relative)).fixture("artifact file");
    let (loaded_bytes, artifact_load) = artifact_owner
        .load_candidate(
            id("load.rep"),
            artifact_file,
            &registry,
            &manifest.artifact_id,
            &artifact_write,
            &artifact_relative,
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .fixture("load artifact");
    assert_eq!(loaded_bytes, bytes);

    let mut state_owner =
        DurableLearnedRoleOwnerV1::new(definition.clone(), id("state.owner.rep"), key)
            .fixture("state owner");
    let initial_state = state_owner
        .seed_initial_state(
            id("state.genesis.rep"),
            b"representation-genesis".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .fixture("genesis");
    let state_path = root.join("state.snapshot");
    state_owner.persist(&state_path).fixture("state snapshot");

    let typed_owner = TypedRoleArtifactOwnerV1::new(id("typed.owner.rep")).fixture("typed owner");
    let evidence = TypedRoleArtifactEvidenceV1 {
        provenance_digest: digest(/*seed*/ 40),
        cas_receipt_digest: artifact_write.content_digest(),
        registry_receipt_digest: artifact_load.registry_head_digest,
        state_checkpoint_digest: initial_state.content_digest(),
        reload_receipt_digest: artifact_load.content_digest(),
    };
    let (artifact, artifact_receipt) = typed_owner
        .bind(definition.clone(), manifest, evidence)
        .fixture("typed artifact");
    let owner = ProductionRoleQualificationOwnerV1::new(
        definition,
        artifact,
        artifact_receipt,
        artifact_owner,
        artifact_write,
        registry,
        &root,
        artifact_relative,
        state_owner,
        state_path,
        initial_state,
        FixtureExecutor,
        /*host_evidence_digest*/ None,
        /*observer_evidence_digest*/ None,
    )
    .fixture("qualification owner");
    (owner, fixture)
}

#[test]
fn qualification_owner_reloads_cas_commits_runtime_state_and_restarts() {
    let (mut owner, root) = setup();
    let artifact = owner.reload_artifact().expect("reload");
    assert_eq!(
        artifact.origin,
        RoleQualificationEvidenceOriginV1::RepositoryQualification
    );
    let input = digest(/*seed*/ 50);
    let step = owner.step(input).expect("step");
    assert_eq!(step.input_frontier_digest, input);
    assert_eq!(
        owner.current_state().state_digest,
        step.state_successor_digest
    );
    let restart = owner
        .exercise_fault(RoleQualificationFaultKindV1::CheckpointRestart)
        .expect("restart");
    assert!(restart.recovered);
    assert!(!restart.no_resurrection_verified);
    root.close().expect("cleanup");
}

#[test]
fn qualification_owner_rollback_uses_checkpoint_owner_and_rejects_unsupported_faults() {
    let (mut owner, root) = setup();
    owner.reload_artifact().expect("reload");
    owner.step(digest(/*seed*/ 51)).expect("step");
    let rollback = owner
        .exercise_fault(RoleQualificationFaultKindV1::Rollback)
        .expect("rollback");
    assert!(rollback.recovered);
    assert!(rollback.rollback_verified);
    assert_eq!(
        owner.current_state().state_digest,
        owner.initial_state.state_digest
    );
    assert_eq!(
        owner.exercise_fault(RoleQualificationFaultKindV1::PowerLossRecovery),
        Err(RoleQualificationOwnerErrorV1::FaultUnavailable)
    );
    root.close().expect("cleanup");
}

#[test]
fn real_qualification_steps_keep_equal_inputs_in_distinct_cell_namespaces() {
    let (mut first, first_root) = setup_for_definition(definition());
    let mut second_definition = definition();
    second_definition.cell_id = id("cell.qualification.rep.second");
    let (mut second, second_root) = setup_for_definition(second_definition);
    let frontier = digest(/*seed*/ 70);
    let first_step = first.step(frontier).expect("first actual step");
    let second_step = second.step(frontier).expect("second actual step");
    assert_eq!(
        first_step.state_successor_digest,
        second_step.state_successor_digest
    );
    assert_ne!(
        first.current_state.operation_id,
        second.current_state.operation_id
    );
    for owner in [&first, &second] {
        let persisted = crate::DurableStateOwnerV1::load(&owner.state_path)
            .expect("actual persisted checkpoint");
        let receipt = &persisted.entries.last().expect("committed step").0;
        assert_eq!(receipt, &owner.current_state);
        assert_eq!(receipt.cell_id, owner.definition.cell_id);
        let reopened = DurableLearnedRoleOwnerV1::reopen(
            &owner.state_path,
            owner.definition.clone(),
            id("state.owner.rep"),
            SigningKey::from_bytes(&[41; 32]),
        )
        .expect("actual authenticated cold reopen");
        assert_eq!(
            Digest32::of_bytes(&reopened.reload(receipt).expect("actual state bytes")),
            receipt.state_digest
        );
    }
    first_root.close().expect("first cleanup");
    second_root.close().expect("second cleanup");
}

#[test]
fn uncertain_qualification_owner_cannot_be_reconstructed_as_ready() {
    let (mut owner, root) = setup();
    let confirmed = std::fs::read(&owner.state_path).expect("confirmed checkpoint");
    let digest = Digest32::of_bytes(&confirmed);
    let temporary = owner
        .state_path
        .with_extension(format!("tmp-{}-{digest}", std::process::id()));
    let retained = b"pre-existing staging bytes";
    std::fs::write(&temporary, retained).expect("retained stage");
    assert!(matches!(
        owner.persist_state(),
        Err(ProductionRoleQualificationOwnerErrorV1::State(
            DurableLearnedRoleOwnerErrorV1::Durable(
                crate::DurableStateError::Indeterminate {
                    snapshot_digest: Some(observed),
                    ..
                }
            )
        )) if observed == digest
    ));
    assert!(owner.state_owner.durability_recovery_required());
    let refused = ProductionRoleQualificationOwnerV1::new(
        owner.definition.clone(),
        owner.artifact.clone(),
        owner.artifact_receipt.clone(),
        owner.artifact_owner.clone(),
        owner.artifact_write.clone(),
        owner.registry.clone(),
        &owner.artifact_root,
        &owner.artifact_relative,
        owner.state_owner.clone(),
        &owner.state_path,
        owner.initial_state.clone(),
        FixtureExecutor,
        /*host_evidence_digest*/ None,
        /*observer_evidence_digest*/ None,
    );
    assert!(matches!(
        refused,
        Err(ProductionRoleQualificationOwnerErrorV1::Durable(
            crate::DurableStateError::RecoveryRequired
        ))
    ));
    let state_before = owner.current_state.clone();
    assert_eq!(
        owner.step(Digest32::of_bytes(b"blocked qualification input")),
        Err(RoleQualificationOwnerErrorV1::StateUnavailable)
    );
    assert_eq!(owner.current_state, state_before);
    assert_eq!(
        std::fs::read(&owner.state_path).expect("checkpoint remains exact"),
        confirmed
    );
    assert_eq!(
        std::fs::read(&temporary).expect("stage remains exact"),
        retained
    );
    root.close().expect("cleanup");
}
