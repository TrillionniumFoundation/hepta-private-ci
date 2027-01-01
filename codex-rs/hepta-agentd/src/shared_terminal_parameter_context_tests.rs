//! Shape-only cache qualification. Dummy signatures below never pass admission;
//! these tests exercise bounded retention, not native owner success or adoption.

use super::*;
use codex_hepta_intelligence::PlasticityAdmissionEvidenceV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_plasticity::GeneratedParameterCandidateSetV3;
use codex_hepta_plasticity::GeneratorCoverageReceiptV1;
use codex_hepta_plasticity::GeneratorCoverageTerminalV1;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterCandidateRequestV2;
use codex_hepta_plasticity::ParameterGeneratorProfileV3;
use codex_hepta_plasticity::ParameterMutationPolicyV1;
use codex_hepta_plasticity::ParameterPlasticitySignalV3;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identifier")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn fixture() -> (
    ParameterPlasticityProductRequestV1,
    ArtifactManifest,
    RegistrySnapshotReceipt,
) {
    let d = digest("shape-only");
    let window = ProposalWindowV2 {
        window_id: id("window"),
        window_digest: d,
    };
    let signed = SignedLearningEvidenceV1 {
        evidence_id: id("not-authenticated"),
        principal_id: id("shape-only"),
        role: LearningEvidenceRoleV1::Generator,
        trust_digest: d,
        scope_digest: d,
        objective_digest: d,
        authority_epoch: 1,
        issued_at: 1,
        expires_at: 100,
        payload_digest: d,
        signature: [0; 64],
    };
    let request = ParameterPlasticityProductRequestV1 {
        proposal_id: id("proposal:shape"),
        generator_profile: ParameterGeneratorProfileV3 {
            selected_artifact_digest: d,
            window: window.clone(),
            norm_layers: Vec::new(),
            mutation_policy: ParameterMutationPolicyV1 {
                policy_id: id("policy"),
                mutation_grammar_digest: d,
                selected_artifact_digest: d,
                window: window.clone(),
                rules: Vec::new(),
                policy_digest: d,
            },
            update_scales: Vec::new(),
            signals: Vec::new(),
        },
        generated: GeneratedParameterCandidateSetV3 {
            selected_artifact_digest: d,
            window: window.clone(),
            norm_layers: Vec::new(),
            candidates: vec![ParameterCandidateRequestV2 {
                candidate_id: id("no-change"),
                kind: ParameterCandidateKindV2::NoChange,
                parameter_deltas: Vec::new(),
            }],
            generator_digest: d,
        },
        coverage: GeneratorCoverageReceiptV1 {
            expected_parameter_set_digest: d,
            actual_signal_set_digest: d,
            gaps: Vec::new(),
            scale_policy_digest: d,
            mutation_grammar_digest: d,
            selected_artifact_digest: d,
            window: window.clone(),
            owner_frontier_digest: d,
            terminal: GeneratorCoverageTerminalV1::ZeroEligibleSignals,
            coverage_digest: d,
        },
        admission: PlasticityAdmissionEvidenceV1 {
            baseline_id: id("baseline"),
            objective_digest: d,
            selected_artifact_digest: d,
            artifact_registry_binding: d,
            artifact_registry_head_digest: d,
            qualification_evidence_head_digest: d,
            owner_evidence_set_digest: d,
            generator_coverage_digest: d,
            window,
            baseline_generation: Generation::new(/*value*/ 1).expect("generation"),
            candidate_generation: Generation::new(/*value*/ 2).expect("generation"),
            dataset_digest: d,
            update_rule_digest: d,
            modulator_digest: d,
            modulator_broadcast_digest: d,
            eligibility_digest: d,
            generator_digest: d,
        },
        generator_attestation: signed.clone(),
        admission_attestation: signed.clone(),
        coverage_attestation: signed,
        no_change_attestation: None,
        evaluations: Vec::new(),
        expected_registry_predecessor: Digest32::ZERO,
    };
    let baseline = ArtifactManifest {
        artifact_id: id("baseline"),
        kind: ArtifactKind::Parameters,
        generation: request.admission.baseline_generation,
        predecessor_id: None,
        content_digest: d,
        objective_digest: d,
        support_digest: d,
        producer_id: id("producer"),
        compatibility_digest: d,
        encoded_size_bytes: 322,
    };
    let current = RegistrySnapshotReceipt {
        binding: d,
        head_digest: d,
        file_digest: d,
        records: 1,
        encoded_bytes: 256,
    };
    (request, baseline, current)
}

fn prepared(
    cache: &ParameterContextCacheV1,
    request: &ParameterPlasticityProductRequestV1,
    baseline: &ArtifactManifest,
    current: RegistrySnapshotReceipt,
) -> Option<RetainedParameterContextV1> {
    cache
        .prepare_exact(
            request,
            baseline,
            current,
            digest("witness"),
            digest("trust"),
            /*now*/ 50,
        )
        .expect("shape accepted by optional cache")
}

#[test]
fn preparation_does_not_publish_and_context_identity_cannot_be_rebound() {
    let (request, baseline, current) = fixture();
    let mut cache = ParameterContextCacheV1::new();
    let proposal_digest = digest("proposal");
    let pending = prepared(&cache, &request, &baseline, current);
    assert!(cache.get(&request.proposal_id, proposal_digest).is_none());
    drop(pending); // Original admission/append/anchor failed: never call retain.
    assert!(cache.entries.is_empty());
    let pending = prepared(&cache, &request, &baseline, current);
    cache.retain_after_commit(pending, proposal_digest);
    let retained = cache
        .get(&request.proposal_id, proposal_digest)
        .expect("retained");
    assert_eq!(
        (&retained.request, &retained.baseline),
        (&request, &baseline)
    );
    assert!(
        cache
            .get(&request.proposal_id, digest("wrong digest"))
            .is_none()
    );
    let before = cache.charge;
    let mut changed = request.clone();
    changed.admission.objective_digest = digest("different objective");
    assert!(
        cache
            .prepare_exact(
                &changed,
                &baseline,
                current,
                digest("witness"),
                digest("trust"),
                /*now*/ 51,
            )
            .is_err()
    );
    let mut changed_baseline = baseline.clone();
    changed_baseline.generation = request.admission.candidate_generation;
    assert!(
        cache
            .prepare_exact(
                &request,
                &changed_baseline,
                current,
                digest("witness"),
                digest("trust"),
                /*now*/ 51,
            )
            .is_err()
    );
    let mut changed_current = current;
    changed_current.file_digest = digest("different current bytes");
    assert!(
        cache
            .prepare_exact(
                &request,
                &baseline,
                changed_current,
                digest("witness"),
                digest("trust"),
                /*now*/ 51,
            )
            .is_err()
    );
    assert_eq!(cache.charge, before);
    assert!(cache.get(&request.proposal_id, proposal_digest).is_some());
    assert!(
        ParameterContextCacheV1::new()
            .get(&request.proposal_id, proposal_digest)
            .is_none()
    );
}

#[test]
fn entry_and_total_byte_caps_evict_only_after_a_successful_commit() {
    let (mut request, baseline, current) = fixture();
    let mut cache = ParameterContextCacheV1::new();
    for index in 0..=MAX_CONTEXTS {
        request.proposal_id = id(&format!("proposal:{index}"));
        let pending = prepared(&cache, &request, &baseline, current);
        cache.retain_after_commit(pending, digest("proposal"));
        assert!(cache.entries.len() <= MAX_CONTEXTS);
        assert!(cache.charge.bytes <= MAX_CONTEXT_BYTES);
        assert!(cache.charge.elements <= MAX_CONTEXT_ELEMENTS);
    }
    assert!(cache.get(&id("proposal:0"), digest("proposal")).is_none());
    assert_eq!(cache.entries.len(), MAX_CONTEXTS);
    request.generator_profile.signals = vec![
        ParameterPlasticitySignalV3 {
            layer_id: id("layer"),
            parameter_id: id("parameter"),
            eligibility: FixedQ32::ONE,
            modulator: FixedQ32::ONE,
            learning_rate: FixedQ32::ONE,
            lower_bound: FixedQ32::ZERO,
            upper_bound: FixedQ32::ONE,
            evidence_digest: digest("signal"),
        };
        512
    ];
    for index in 0..16 {
        request.proposal_id = id(&format!("large:{index}"));
        let pending = prepared(&cache, &request, &baseline, current);
        assert!(pending.is_some());
        cache.retain_after_commit(pending, digest("proposal"));
        assert!(cache.charge.bytes <= MAX_CONTEXT_BYTES);
    }
    assert!(cache.entries.len() < MAX_CONTEXTS);
    assert!(cache.get(&id("large:15"), digest("proposal")).is_some());
    let recomputed = ContextCharge {
        bytes: CACHE_INLINE_BYTES
            + cache
                .entries
                .iter()
                .map(|entry| entry.charge.bytes)
                .sum::<usize>(),
        elements: cache
            .entries
            .iter()
            .map(|entry| entry.charge.elements)
            .sum(),
    };
    assert_eq!(cache.charge, recomputed);
}

#[test]
fn independent_element_budget_and_over_budget_skip_preserve_existing_context() {
    let (mut request, baseline, current) = fixture();
    let mut cache = ParameterContextCacheV1::new();
    let mut first = prepared(&cache, &request, &baseline, current).expect("first");
    // Isolate accounting from payload shape: emulate an already charged entry
    // with many small vector elements, while keeping bytes below their own cap.
    first.charge.elements = MAX_CONTEXT_ELEMENTS;
    cache.retain_after_commit(Some(first), digest("proposal"));
    request.proposal_id = id("second");
    let pending = prepared(&cache, &request, &baseline, current);
    cache.retain_after_commit(pending, digest("proposal"));
    assert!(
        cache
            .get(&id("proposal:shape"), digest("proposal"))
            .is_none()
    );
    assert!(cache.get(&id("second"), digest("proposal")).is_some());
    let before = cache.charge;
    request.proposal_id = id("over-budget");
    request.generator_profile.update_scales = vec![FixedQ32::ONE; MAX_CONTEXT_ELEMENTS + 1];
    assert!(prepared(&cache, &request, &baseline, current).is_none());
    assert_eq!(cache.charge, before);
    assert!(cache.get(&id("second"), digest("proposal")).is_some());
}
