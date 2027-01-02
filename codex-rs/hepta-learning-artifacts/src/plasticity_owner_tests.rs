use pretty_assertions::assert_eq;

use super::*;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactState;
use codex_hepta_cell_roles::PlasticityCandidateQualificationReceiptV1;
use codex_hepta_cell_roles::RoleMetricDecisionDispositionV1;
use codex_hepta_cell_roles::RoleMetricDecisionReceiptV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use ed25519_dalek::SigningKey;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn parent() -> ArtifactManifest {
    ArtifactManifest {
        artifact_id: id("plasticity.parent"),
        kind: ArtifactKind::Parameters,
        generation: Generation::new(1).expect("generation"),
        predecessor_id: None,
        content_digest: digest("parent-payload"),
        objective_digest: digest("objective"),
        support_digest: digest("support"),
        producer_id: id("parent-producer"),
        compatibility_digest: digest("compatibility"),
        encoded_size_bytes: 14,
    }
}

fn candidate(payload: &[u8]) -> ArtifactManifest {
    ArtifactManifest {
        artifact_id: id("plasticity.candidate"),
        kind: ArtifactKind::Parameters,
        generation: Generation::new(2).expect("generation"),
        predecessor_id: Some(id("plasticity.parent")),
        content_digest: Digest32::of_bytes(payload),
        objective_digest: digest("objective"),
        support_digest: digest("support-next"),
        producer_id: id("plasticity.producer"),
        compatibility_digest: digest("compatibility"),
        encoded_size_bytes: payload.len() as u64,
    }
}

fn registry() -> ArtifactRegistry {
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register.parent"),
            manifest: parent(),
        })
        .expect("parent registry");
    registry
}

fn root(label: &str) -> std::path::PathBuf {
    let root = std::env::temp_dir().join(format!(
        "hepta-plasticity-owner-{label}-{}",
        std::process::id()
    ));
    std::fs::create_dir_all(&root).expect("root");
    root
}

#[test]
fn materialize_retain_quarantine_and_rollback_bind_exact_candidate_bytes() {
    let payload = b"candidate-parameters-v1";
    let mut registry = registry();
    let expected_head = registry.snapshot().head_digest;
    let mut owner = PlasticityCandidateOwnerV1::begin(
        id("plasticity.operation"),
        id("plasticity.producer"),
        id("plasticity.evaluator"),
        candidate(payload),
        expected_head,
    )
    .expect("begin");
    let cas = ArtifactCasOwnerV1::new(
        id("plasticity.cas-owner"),
        SigningKey::from_bytes(&[71; 32]),
    )
    .expect("cas owner");
    let root = root("lifecycle");
    let materialized = owner
        .materialize(
            &mut registry,
            &cas,
            &root,
            "candidate.bin",
            payload,
            None,
            None,
        )
        .expect("materialize");
    assert_eq!(owner.phase(), PlasticityCandidatePhaseV1::Materialized);
    assert_eq!(materialized.artifact_digest, Digest32::of_bytes(payload));
    assert_eq!(
        registry.state(&id("plasticity.candidate")),
        Some(ArtifactState::Candidate)
    );
    let forged_qualification = PlasticityCandidateQualificationReceiptV1 {
        schema: "hepta.cell-role.plasticity-candidate-qualification.v1",
        candidate_id: id("plasticity.candidate"),
        cell_id: id("plasticity.cell"),
        baseline_generation: Generation::new(1).expect("generation"),
        candidate_generation: Generation::new(2).expect("generation"),
        selected_snapshot_digest: digest("parent-payload"),
        candidate_snapshot_digest: Digest32::ZERO,
        candidate_artifact_receipt_digest: digest("artifact-receipt"),
        trust_region_digest: digest("trust"),
        rollback_predecessor_digest: digest("parent-payload"),
        no_change_baseline_digest: digest("baseline"),
        retention_receipt_digest: digest("retention"),
        forgetting_receipt_digest: digest("forgetting"),
        rollback_receipt_digest: digest("rollback"),
        resource_receipt_digest: digest("resource"),
        future_window_digest: digest("future"),
        metric_profile_digest: digest("profile"),
        metric_receipt_digest: digest("metrics"),
        proposer_id: id("plasticity.producer"),
        evaluator_id: id("plasticity.evaluator"),
        authority: AuthorityPosture::DENY_ALL,
        qualification_digest: Digest32::ZERO,
    };
    let forged_decision = RoleMetricDecisionReceiptV1 {
        schema: "hepta.cell-role.metric-decision.v1",
        cell_id: id("plasticity.cell"),
        generation: Generation::new(2).expect("generation"),
        role: codex_hepta_types::CellRoleV1::Plasticity,
        profile_digest: digest("profile"),
        policy_digest: digest("policy"),
        metric_receipt_digest: digest("metrics"),
        disposition: RoleMetricDecisionDispositionV1::Pass,
        failed_metrics: vec![],
        insufficient_metrics: vec![],
        authority: AuthorityPosture::DENY_ALL,
        decision_digest: digest("decision"),
    };
    assert_eq!(
        owner.retain_evaluated(&registry, &forged_qualification, &forged_decision),
        Err(PlasticityCandidateOwnerErrorV1::QualificationBinding)
    );
    assert_eq!(
        owner.retain(
            &registry,
            id("plasticity.producer"),
            digest("self-evidence")
        ),
        Err(PlasticityCandidateOwnerErrorV1::EvaluatorIsProducer)
    );

    let retained = owner
        .retain(
            &registry,
            id("plasticity.evaluator"),
            digest("future-window"),
        )
        .expect("retain");
    assert_eq!(retained.disposition, PlasticityCandidatePhaseV1::Retained);
    assert!(registry.is_eligible(&id("plasticity.candidate")));

    let quarantined = owner
        .quarantine(
            &mut registry,
            id("plasticity.evaluator"),
            digest("negative-transfer"),
        )
        .expect("quarantine");
    assert_eq!(
        quarantined.disposition,
        PlasticityCandidatePhaseV1::Quarantined
    );
    assert_eq!(
        registry.state(&id("plasticity.candidate")),
        Some(ArtifactState::Quarantined)
    );

    let rollback = owner.rollback(&registry).expect("rollback");
    assert!(rollback.rollback_verified);
    assert_eq!(rollback.predecessor_id, id("plasticity.parent"));
    assert!(registry.is_eligible(&id("plasticity.parent")));
    assert!(!registry.is_eligible(&id("plasticity.candidate")));
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn failed_payload_does_not_commit_registry_and_producer_cannot_evaluate() {
    let payload = b"candidate-parameters-v1";
    let mut registry = registry();
    let expected_head = registry.snapshot().head_digest;
    let mut owner = PlasticityCandidateOwnerV1::begin(
        id("plasticity.operation.failed"),
        id("plasticity.producer"),
        id("plasticity.evaluator"),
        candidate(payload),
        expected_head,
    )
    .expect("begin");
    let cas = ArtifactCasOwnerV1::new(
        id("plasticity.cas-owner.failed"),
        SigningKey::from_bytes(&[72; 32]),
    )
    .expect("cas owner");
    let root = root("failed");
    let result = owner.materialize(
        &mut registry,
        &cas,
        &root,
        "candidate.bin",
        b"wrong-payload",
        None,
        None,
    );
    assert!(result.is_err());
    assert_eq!(owner.phase(), PlasticityCandidatePhaseV1::Prepared);
    assert!(registry.manifest(&id("plasticity.candidate")).is_none());
    assert_eq!(
        owner.retain(&registry, id("plasticity.producer"), digest("evidence")),
        Err(PlasticityCandidateOwnerErrorV1::EvaluatorIsProducer)
    );
    let _ = std::fs::remove_dir_all(root);
}

fn materialized_for_evaluation(
    generation: u64,
) -> (
    tempfile::TempDir,
    ArtifactRegistry,
    PlasticityCandidateOwnerV1,
) {
    let root = tempfile::tempdir().expect("isolated CAS directory");
    let payload = b"candidate-parameters-v1";
    let mut registry = registry();
    let mut manifest = candidate(payload);
    manifest.generation = Generation::new(generation).expect("candidate generation");
    let mut owner = PlasticityCandidateOwnerV1::begin(
        id("plasticity.operation.identity"),
        manifest.producer_id.clone(),
        id("plasticity.evaluator"),
        manifest,
        registry.snapshot().head_digest,
    )
    .expect("owner");
    let cas = ArtifactCasOwnerV1::new(
        id("plasticity.cas-owner.identity"),
        SigningKey::from_bytes(&[73; 32]),
    )
    .expect("CAS owner");
    owner
        .materialize(
            &mut registry,
            &cas,
            root.path(),
            "candidate.bin",
            payload,
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("actual CAS materialization");
    let loaded = crate::read_candidate_payload(
        std::fs::File::open(root.path().join("candidate.bin")).expect("open CAS payload"),
        &registry,
        &owner.manifest.artifact_id,
    )
    .expect("read through existing payload verifier");
    assert_eq!(loaded, payload.to_vec());
    (root, registry, owner)
}

// This fixture encodes a supplied receipt; it is not a qualification producer.
// Its validity is checked by the existing verifier before each owner call.
fn seal_evaluation_fixture(value: &mut PlasticityCandidateQualificationReceiptV1) {
    let mut bytes = b"hepta.cell-role.plasticity-candidate-qualification.v1".to_vec();
    bytes.extend_from_slice(value.schema.as_bytes());
    for identity in [&value.candidate_id, &value.cell_id] {
        let raw = identity.as_str().as_bytes();
        bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
        bytes.extend_from_slice(raw);
    }
    bytes.extend_from_slice(&value.baseline_generation.get().to_be_bytes());
    bytes.extend_from_slice(&value.candidate_generation.get().to_be_bytes());
    for pin in [
        value.selected_snapshot_digest,
        value.candidate_snapshot_digest,
        value.candidate_artifact_receipt_digest,
        value.trust_region_digest,
        value.rollback_predecessor_digest,
        value.no_change_baseline_digest,
        value.retention_receipt_digest,
        value.forgetting_receipt_digest,
        value.rollback_receipt_digest,
        value.resource_receipt_digest,
        value.future_window_digest,
        value.metric_profile_digest,
        value.metric_receipt_digest,
    ] {
        bytes.extend_from_slice(pin.as_array());
    }
    for identity in [&value.proposer_id, &value.evaluator_id] {
        let raw = identity.as_str().as_bytes();
        bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
        bytes.extend_from_slice(raw);
    }
    bytes.push(value.authority.flags().wire_mask());
    value.qualification_digest = Digest32::of_bytes(&bytes);
}

fn evaluation_fixture(
    owner: &PlasticityCandidateOwnerV1,
    registry: &ArtifactRegistry,
    generations: (u64, u64),
    proposer: &str,
    metric_cell: &str,
    metric_value: i64,
) -> (
    PlasticityCandidateQualificationReceiptV1,
    RoleMetricDecisionReceiptV1,
) {
    use codex_hepta_cell_roles::CellRoleMetricProfileV1;
    use codex_hepta_cell_roles::CellRoleMetricReceiptV1;
    use codex_hepta_cell_roles::CellRoleMetricV1;
    use codex_hepta_cell_roles::RoleMetricAcceptancePolicyV1;
    use codex_hepta_cell_roles::RoleMetricDirectionV1;
    use codex_hepta_cell_roles::RoleMetricThresholdV1;
    use codex_hepta_types::CellRoleV1;

    let predecessor = registry
        .manifest(
            owner
                .manifest
                .predecessor_id
                .as_ref()
                .expect("predecessor id"),
        )
        .expect("actual predecessor manifest");
    let profile = CellRoleMetricProfileV1::standard_for_role(
        CellRoleV1::Plasticity,
        owner.manifest.objective_digest,
        predecessor.content_digest,
        digest("identity-test-policy"),
        digest("identity-test-future-window"),
    );
    let policy = RoleMetricAcceptancePolicyV1::new(
        &profile,
        profile
            .required_metrics
            .iter()
            .map(|kind| RoleMetricThresholdV1 {
                kind: *kind,
                direction: RoleMetricDirectionV1::AtMost,
                threshold_value: 0,
                tolerance: 0,
                minimum_sample_count: 1,
            })
            .collect(),
    )
    .expect("frozen metric policy");
    let metrics = CellRoleMetricReceiptV1 {
        cell_id: id(metric_cell),
        generation: Generation::new(generations.1).expect("metric generation"),
        role: profile.role,
        proposer_id: id(proposer),
        evaluator_id: owner.evaluator_id.clone(),
        profile_digest: profile.content_digest().expect("profile pin"),
        baseline_digest: profile.no_change_baseline_digest,
        evaluation_window_digest: profile.future_window_digest,
        metrics: profile
            .required_metrics
            .iter()
            .map(|kind| CellRoleMetricV1 {
                kind: *kind,
                unit: kind.unit(),
                value: metric_value,
                sample_count: 1,
                observation_digest: digest("identity-test-observation"),
            })
            .collect(),
        evidence_digest: digest("identity-test-metric-evidence"),
        authority: AuthorityPosture::DENY_ALL,
    };
    let decision = policy
        .evaluate(&profile, &metrics)
        .expect("real policy evaluation");
    decision
        .validate_against(&policy, &profile, &metrics)
        .expect("complete decision");
    let mut qualification = PlasticityCandidateQualificationReceiptV1 {
        schema: "hepta.cell-role.plasticity-candidate-qualification.v1",
        candidate_id: owner.manifest.artifact_id.clone(),
        cell_id: id("plasticity.cell"),
        baseline_generation: Generation::new(generations.0).expect("baseline generation"),
        candidate_generation: metrics.generation,
        selected_snapshot_digest: predecessor.content_digest,
        candidate_snapshot_digest: owner.manifest.content_digest,
        candidate_artifact_receipt_digest: owner
            .materialization()
            .expect("materialization")
            .receipt_digest,
        trust_region_digest: digest("identity-test-trust-region"),
        rollback_predecessor_digest: predecessor.content_digest,
        no_change_baseline_digest: profile.no_change_baseline_digest,
        retention_receipt_digest: digest("identity-test-retention"),
        forgetting_receipt_digest: digest("identity-test-forgetting"),
        rollback_receipt_digest: digest("identity-test-rollback"),
        resource_receipt_digest: digest("identity-test-resource"),
        future_window_digest: profile.future_window_digest,
        metric_profile_digest: metrics.profile_digest,
        metric_receipt_digest: decision.metric_receipt_digest,
        proposer_id: metrics.proposer_id,
        evaluator_id: metrics.evaluator_id,
        authority: AuthorityPosture::DENY_ALL,
        qualification_digest: Digest32::ZERO,
    };
    seal_evaluation_fixture(&mut qualification);
    codex_hepta_cell_roles::verify_plasticity_candidate_qualification_v1(&qualification)
        .expect("self-consistent qualification before owner binding");
    (qualification, decision)
}

fn assert_evaluation_rejected_without_mutation(
    owner: &mut PlasticityCandidateOwnerV1,
    registry: &mut ArtifactRegistry,
    qualification: &PlasticityCandidateQualificationReceiptV1,
    decision: &RoleMetricDecisionReceiptV1,
    expected: PlasticityCandidateOwnerErrorV1,
) {
    let before = (
        owner.phase,
        owner.materialization.clone(),
        owner.disposition.clone(),
        owner.rollback.clone(),
        registry.snapshot(),
    );
    assert_eq!(
        owner.retain_evaluated(registry, qualification, decision),
        Err(expected.clone())
    );
    assert_eq!(
        owner.quarantine_evaluated(registry, qualification, decision),
        Err(expected)
    );
    assert_eq!(
        (
            owner.phase,
            owner.materialization.clone(),
            owner.disposition.clone(),
            owner.rollback.clone(),
            registry.snapshot(),
        ),
        before
    );
}

#[test]
fn evaluated_dispositions_bind_both_actual_manifest_generations() {
    // Registry deliberately permits generation jumps. The predecessor must be
    // read from that registry, never inferred as candidate_generation - 1.
    for generations in [(1, 2), (2, 3)] {
        let (_root, mut registry, mut owner) = materialized_for_evaluation(/*generation*/ 3);
        let (qualification, decision) = evaluation_fixture(
            &owner,
            &registry,
            generations,
            "plasticity.producer",
            "plasticity.cell",
            /*metric_value*/ 0,
        );
        assert_evaluation_rejected_without_mutation(
            &mut owner,
            &mut registry,
            &qualification,
            &decision,
            PlasticityCandidateOwnerErrorV1::QualificationBinding,
        );
    }
}

#[test]
fn evaluated_dispositions_bind_proposer_and_metric_cell() {
    for (proposer, metric_cell, expected) in [
        (
            "another.proposer",
            "plasticity.cell",
            PlasticityCandidateOwnerErrorV1::QualificationBinding,
        ),
        (
            "plasticity.producer",
            "another.cell",
            PlasticityCandidateOwnerErrorV1::MetricDecisionBinding,
        ),
    ] {
        let (_root, mut registry, mut owner) = materialized_for_evaluation(/*generation*/ 2);
        let (qualification, decision) = evaluation_fixture(
            &owner,
            &registry,
            /*generations*/ (1, 2),
            proposer,
            metric_cell,
            /*metric_value*/ 0,
        );
        assert_evaluation_rejected_without_mutation(
            &mut owner,
            &mut registry,
            &qualification,
            &decision,
            expected,
        );
    }
}

#[test]
fn exact_evaluation_keeps_original_retain_quarantine_and_rollback_path() {
    let (root, mut registry, mut owner) = materialized_for_evaluation(/*generation*/ 2);
    let (qualification, decision) = evaluation_fixture(
        &owner,
        &registry,
        /*generations*/ (1, 2),
        "plasticity.producer",
        "plasticity.cell",
        /*metric_value*/ 0,
    );
    let head_before = registry.snapshot();
    let retained = owner
        .retain_evaluated(&registry, &qualification, &decision)
        .expect("retain");
    assert_eq!(retained.disposition, PlasticityCandidatePhaseV1::Retained);
    assert_eq!(retained.evidence_digest, qualification.qualification_digest);
    assert_eq!(registry.snapshot(), head_before);
    let (negative, failed) = evaluation_fixture(
        &owner,
        &registry,
        /*generations*/ (1, 2),
        "plasticity.producer",
        "plasticity.cell",
        /*metric_value*/ 1,
    );
    assert_eq!(failed.disposition, RoleMetricDecisionDispositionV1::Fail);
    let quarantined = owner
        .quarantine_evaluated(&mut registry, &negative, &failed)
        .expect("quarantine");
    assert_eq!(
        quarantined.disposition,
        PlasticityCandidatePhaseV1::Quarantined
    );
    assert_eq!(quarantined.evidence_digest, negative.qualification_digest);
    let rollback = owner.rollback(&registry).expect("original rollback");
    assert_eq!(rollback.predecessor_id, parent().artifact_id);
    assert!(registry.is_eligible(&parent().artifact_id));
    assert!(!registry.is_eligible(&owner.manifest.artifact_id));
    assert_eq!(
        std::fs::read(root.path().join("candidate.bin")).expect("unchanged immutable payload"),
        b"candidate-parameters-v1".to_vec()
    );
}
