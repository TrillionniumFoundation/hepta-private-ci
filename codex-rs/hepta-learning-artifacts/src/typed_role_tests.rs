use super::*;
use crate::ArtifactCasOwnerV1;
use crate::ArtifactEvent;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactRegistry;
use crate::StateCheckpointOwnerV1;
use codex_hepta_cell_roles::CellRoleMetricKindV1;
use codex_hepta_cell_roles::CellRoleMetricV1;
use codex_hepta_cell_roles::RoleMetricDecisionDispositionV1;
use codex_hepta_cell_roles::RoleMetricDirectionV1;
use codex_hepta_cell_roles::RoleMetricThresholdV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::CellUpdateModeV1;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn definition(role: CellRoleV1) -> CellDefinitionV2 {
    let owner = id("hepta.role::owner");
    let fallback_role = if role == CellRoleV1::Representation {
        Some(CellRoleV1::MemoryRead)
    } else {
        Some(CellRoleV1::Representation)
    };
    let profile = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: digest(1),
        output_schema_digest: digest(2),
        state_schema_digest: digest(3),
        input_port_digest: digest(4),
        output_port_digest: digest(5),
        termination_port_digest: digest(6),
        owner_module: owner.clone(),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role,
        objective_digest: digest(7),
        resource_budget_digest: digest(8),
        evaluation_profile_digest: digest(9),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.typed-role.1"),
        generation: Generation::new(2).expect("generation"),
        scope_digest: digest(10),
        lineage_digest: digest(11),
        role,
        state_schema_digest: profile.state_schema_digest,
        parameter_bundle_digest: digest(12),
        port_abi_digest: digest(13),
        owner_module: owner,
        objective_digest: profile.objective_digest,
        fallback_role: profile.fallback_role,
        evidence_owner: id("observer.typed-role"),
        capability_profile: profile,
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn manifest(definition: &CellDefinitionV2) -> CellParameterBundleManifestV1 {
    let mut value = CellParameterBundleManifestV1 {
        artifact_id: definition.cell_id.clone(),
        cell_id: definition.cell_id.clone(),
        parent_artifact_id: id("cell.typed-role.parent"),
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
        producer_id: id("producer.typed-role"),
        encoded_size_bytes: 128,
        manifest_digest: Digest32::ZERO,
    };
    value.manifest_digest = value.content_digest();
    value
}

fn step(definition: &CellDefinitionV2) -> CellStepReceiptV1 {
    CellStepReceiptV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        scope_digest: definition.scope_digest,
        role: definition.role,
        capability_digest: definition.capability_digest().expect("capability"),
        input_frontier_digest: digest(31),
        state_predecessor_digest: digest(32),
        state_successor_digest: digest(33),
        output_digest: digest(34),
        uncertainty_ppm: 10,
        ood_ppm: 20,
        resource_receipt_digest: digest(35),
        evidence_digest: digest(36),
        status: CellStepStatusV1::Accepted,
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn evidence() -> TypedRoleArtifactEvidenceV1 {
    TypedRoleArtifactEvidenceV1 {
        provenance_digest: digest(40),
        cas_receipt_digest: digest(41),
        registry_receipt_digest: digest(42),
        state_checkpoint_digest: digest(43),
        reload_receipt_digest: digest(44),
    }
}

fn artifact(role: CellRoleV1) -> (TypedRoleArtifactV1, TypedRoleArtifactReceiptV1) {
    let definition = definition(role);
    TypedRoleArtifactOwnerV1::new(id("owner.typed-role"))
        .expect("owner")
        .bind(definition.clone(), manifest(&definition), evidence())
        .expect("artifact")
}

#[test]
fn artifact_rejects_dedicated_or_control_roles() {
    for role in [
        CellRoleV1::MemoryRead,
        CellRoleV1::Plasticity,
        CellRoleV1::Router,
    ] {
        let definition = definition(role);
        let result = TypedRoleArtifactOwnerV1::new(id("owner.typed-role"))
            .expect("owner")
            .bind(definition.clone(), manifest(&definition), evidence());
        assert!(matches!(
            result,
            Err(TypedRoleOwnerErrorV1::UnsupportedRole(actual)) if actual == role
        ));
    }
}

#[test]
fn artifact_owner_accepts_every_generic_learned_role() {
    for role in [
        CellRoleV1::Representation,
        CellRoleV1::Predictor,
        CellRoleV1::Value,
        CellRoleV1::Decision,
        CellRoleV1::Evaluator,
    ] {
        let (artifact, receipt) = artifact(role);
        artifact.validate().expect("artifact");
        receipt.validate_against(&artifact).expect("receipt");
        let owner = TypedRoleArtifactOwnerV1::new(id("owner.typed-role")).expect("owner");
        let adapter_step = CellRoleStepV1 {
            result: (),
            receipt: step(&artifact.definition),
        };
        let step = owner
            .record_adapter_step(&artifact, &adapter_step)
            .expect("step");
        owner
            .replay_adapter_step(&artifact, &step, &adapter_step)
            .expect("replay");
    }
}

#[test]
fn registered_artifact_step_and_replay_are_deterministic() {
    let role = CellRoleV1::Predictor;
    let definition = definition(role);
    let parameter_manifest = manifest(&definition);
    let parent = ArtifactManifest {
        artifact_id: parameter_manifest.parent_artifact_id.clone(),
        kind: ArtifactKind::Parameters,
        generation: Generation::new(1).expect("generation"),
        predecessor_id: None,
        content_digest: parameter_manifest.parent_bundle_digest,
        objective_digest: parameter_manifest.objective_digest,
        support_digest: parameter_manifest.lineage_digest,
        producer_id: id("producer.typed-role-parent"),
        compatibility_digest: parameter_manifest.compatibility_digest,
        encoded_size_bytes: 128,
    };
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("event.typed-role-parent"),
            manifest: parent,
        })
        .expect("parent");
    registry
        .append(ArtifactEvent::Register {
            event_id: id("event.typed-role-child"),
            manifest: parameter_manifest.as_registry_manifest(),
        })
        .expect("child");
    let owner = TypedRoleArtifactOwnerV1::new(id("owner.typed-role")).expect("owner");
    let (artifact, receipt) = owner
        .bind_registered(
            &registry,
            definition.clone(),
            parameter_manifest,
            evidence(),
        )
        .expect("registered artifact");
    receipt.validate_against(&artifact).expect("receipt");
    let step = step(&definition);
    let execution = owner.record_step(&artifact, &step).expect("step");
    execution.validate_against(&artifact).expect("step receipt");
    owner
        .replay_step(&artifact, &execution, &step)
        .expect("replay");
    let mut changed = step;
    changed.output_digest = digest(99);
    assert_eq!(
        owner.replay_step(&artifact, &execution, &changed),
        Err(TypedRoleOwnerErrorV1::ReplayMismatch)
    );
}

#[test]
fn production_artifact_state_lifecycle_binds_as_one_role_owner_input() {
    let key = ed25519_dalek::SigningKey::from_bytes(&[91; 32]);
    let mut definition = definition(CellRoleV1::Representation);
    let payload = b"representation-parameters-v1";
    definition.parameter_bundle_digest = Digest32::of_bytes(payload);
    let mut parameter_manifest = manifest(&definition);
    parameter_manifest.child_bundle_digest = definition.parameter_bundle_digest;
    parameter_manifest.encoded_size_bytes = payload.len() as u64;
    parameter_manifest.manifest_digest = parameter_manifest.content_digest();

    let parent = ArtifactManifest {
        artifact_id: parameter_manifest.parent_artifact_id.clone(),
        kind: ArtifactKind::Parameters,
        generation: Generation::new(1).expect("generation"),
        predecessor_id: None,
        content_digest: parameter_manifest.parent_bundle_digest,
        objective_digest: parameter_manifest.objective_digest,
        support_digest: parameter_manifest.lineage_digest,
        producer_id: id("producer.typed-role-parent"),
        compatibility_digest: parameter_manifest.compatibility_digest,
        encoded_size_bytes: 1,
    };
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("event.production-parent"),
            manifest: parent,
        })
        .expect("parent");
    registry
        .append(ArtifactEvent::Register {
            event_id: id("event.production-child"),
            manifest: parameter_manifest.as_registry_manifest(),
        })
        .expect("child");

    let root = std::env::temp_dir().join(format!(
        "hepta-typed-role-production-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    ));
    std::fs::create_dir(&root).expect("root");
    let cas = ArtifactCasOwnerV1::new(id("cas.typed-role"), key.clone()).expect("cas");
    let host = Some(Digest32::of_bytes(b"real-host-evidence"));
    let observer = Some(Digest32::of_bytes(b"independent-observer-evidence"));
    let write = cas
        .write_candidate(
            id("operation.production-write"),
            &root,
            "representation.bin",
            &registry,
            &parameter_manifest.artifact_id,
            payload,
            host,
            observer,
        )
        .expect("write");
    let file = std::fs::File::open(root.join("representation.bin")).expect("payload");
    let (_bytes, load) = cas
        .load_candidate(
            id("operation.production-load"),
            file,
            &registry,
            &parameter_manifest.artifact_id,
            &write,
            "representation.bin",
            host,
            observer,
        )
        .expect("load");
    let mut state_owner =
        StateCheckpointOwnerV1::new(id("state.typed-role"), key.clone()).expect("state");
    let state = state_owner
        .commit(
            id("operation.production-state"),
            definition.cell_id.clone(),
            definition.generation,
            definition.state_schema_digest,
            Digest32::ZERO,
            b"initial-role-state".to_vec(),
            host,
            observer,
        )
        .expect("state commit");
    let owner = TypedRoleArtifactOwnerV1::new(id("owner.typed-role.production")).expect("owner");
    let (artifact, receipt) = owner
        .bind_production(
            &registry,
            &key.verifying_key(),
            definition,
            parameter_manifest,
            &write,
            &load,
            &state,
        )
        .expect("production binding");
    artifact.validate().expect("artifact");
    receipt.validate_against(&artifact).expect("receipt");
    std::fs::remove_dir_all(root).expect("cleanup");
}

#[test]
fn evaluation_binds_role_baseline_future_window_and_independent_evaluator() {
    let role = CellRoleV1::Value;
    let (artifact, _) = artifact(role);
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        digest(50),
        digest(51),
        digest(52),
        digest(53),
    );
    let metrics = CellRoleMetricReceiptV1 {
        cell_id: artifact.definition.cell_id.clone(),
        generation: artifact.definition.generation,
        role,
        proposer_id: id("proposal.typed-role"),
        evaluator_id: id("observer.typed-role"),
        profile_digest: profile.content_digest().expect("profile"),
        baseline_digest: profile.no_change_baseline_digest,
        evaluation_window_digest: profile.future_window_digest,
        metrics: CellRoleMetricKindV1::standard_for_role(role)
            .iter()
            .enumerate()
            .map(|(index, kind)| CellRoleMetricV1 {
                kind: *kind,
                unit: kind.unit(),
                value: if kind.permits_negative() { -1 } else { 1 },
                sample_count: 10,
                observation_digest: digest(60 + index as u8),
            })
            .collect(),
        evidence_digest: digest(70),
        authority: AuthorityPosture::DENY_ALL,
    };
    let evaluator = TypedRoleEvaluationOwnerV1::new(id("observer.typed-role")).expect("evaluator");
    let receipt = evaluator
        .record(&artifact, &profile, &metrics)
        .expect("evaluation");
    receipt
        .validate_against(&artifact, &profile, &metrics)
        .expect("evaluation replay");
    let policy = RoleMetricAcceptancePolicyV1::new(
        &profile,
        profile
            .required_metrics
            .iter()
            .map(|kind| RoleMetricThresholdV1 {
                kind: *kind,
                direction: RoleMetricDirectionV1::AtMost,
                threshold_value: 1_000_000,
                tolerance: 0,
                minimum_sample_count: 1,
            })
            .collect(),
    )
    .expect("policy");
    let (evaluation, decision) = evaluator
        .evaluate_policy(&artifact, &profile, &policy, &metrics)
        .expect("policy evaluation");
    assert_eq!(decision.disposition, RoleMetricDecisionDispositionV1::Pass);
    evaluation
        .validate_against(&artifact, &profile, &metrics)
        .expect("evaluation remains bound");
    for substituted_subject in 0..2 {
        let mut other_metrics = metrics.clone();
        if substituted_subject == 0 {
            other_metrics.cell_id = id("cell.typed-role.other");
        } else {
            other_metrics.generation = Generation::new(3).expect("other generation");
        }
        other_metrics
            .validate_structure_against(&profile)
            .expect("individually well-formed other-subject metrics");
        let mut resealed = receipt.clone();
        resealed.metric_receipt_digest = other_metrics.content_digest(&profile).expect("metrics");
        resealed.receipt_digest = resealed.content_digest();
        assert_eq!(
            resealed.validate_against(&artifact, &profile, &other_metrics),
            Err(TypedRoleOwnerErrorV1::EvaluationBinding)
        );
    }

    let mut self_evaluation = metrics;
    self_evaluation.evaluator_id = self_evaluation.proposer_id.clone();
    assert!(
        evaluator
            .record(&artifact, &profile, &self_evaluation)
            .is_err()
    );
}
