use super::*;
use std::fs::File;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_intelligence::AnchoredPlasticityWriterV1;
use codex_hepta_intelligence::PlasticityAdmissionEvidenceV1;
use codex_hepta_intelligence::PlasticityAnchorCommitterV1;
use codex_hepta_intelligence::TopologyAdmissionEvidenceV1;
use codex_hepta_intelligence::no_change_disposition_signing_payload_v1;
use codex_hepta_intelligence::propose_authenticated_parameter_plasticity_v1;
use codex_hepta_intelligence::propose_authenticated_topology_plasticity_v1;
use codex_hepta_intelligence::topology_evaluation_signing_payload_v1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_plasticity::DurableRegistryAnchorV1;
use codex_hepta_plasticity::DurableTopologyProposalRegistryV1;
use codex_hepta_plasticity::GeneratorCoverageGapReasonV1;
use codex_hepta_plasticity::GeneratorCoverageGapV1;
use codex_hepta_plasticity::LayerNormDenominatorV2;
use codex_hepta_plasticity::ParameterGeneratorProfileV3;
use codex_hepta_plasticity::ParameterMutationRuleV1;
use codex_hepta_plasticity::ParameterMutationSurfaceV1;
use codex_hepta_plasticity::ParameterPlasticitySignalV3;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_plasticity::TopologyChangeV2;
use codex_hepta_plasticity::TopologyOperationV2;
use codex_hepta_plasticity::build_generator_coverage_receipt_v1;
use codex_hepta_plasticity::build_parameter_mutation_policy_v1;
use codex_hepta_plasticity::build_writer_handoff_plan_v1;
use codex_hepta_plasticity::generate_parameter_candidates_v3;
use codex_hepta_plasticity::parameter_generator_signing_payload_v3;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::tempfile;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identifier")
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("fixture generation")
}

struct Trust {
    keys: [SigningKey; 3],
    principals: Vec<AuthenticatedPrincipalV1>,
    verifier: LearningEvidenceVerifierV1,
}

impl Trust {
    fn new() -> Self {
        let keys = [
            SigningKey::from_bytes(&[41; 32]),
            SigningKey::from_bytes(&[42; 32]),
            SigningKey::from_bytes(&[43; 32]),
        ];
        let principals = keys
            .iter()
            .enumerate()
            .map(|(index, key)| AuthenticatedPrincipalV1 {
                principal_id: id(&format!("iteration-principal:{index}")),
                credential_chain_digest: digest(format!("credential:{index}").as_bytes()),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest(b"iteration-scope"),
                authority_epoch: 3,
                authenticated_at: 10,
                expires_at: 100,
            })
            .collect::<Vec<_>>();
        let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: digest(b"iteration-scope"),
            objective_digest: digest(b"iteration-objective"),
            authority_epoch: 3,
            signers: principals
                .iter()
                .zip(&keys)
                .enumerate()
                .map(|(index, (principal, key))| TrustedLearningSignerV1 {
                    principal: principal.clone(),
                    controller_id: id(&format!("iteration-controller:{index}")),
                    verifying_key: key.verifying_key().to_bytes(),
                    roles: vec![match index {
                        0 => LearningEvidenceRoleV1::Generator,
                        1 => LearningEvidenceRoleV1::Observer,
                        _ => LearningEvidenceRoleV1::Evaluator,
                    }],
                    revoked_at: None,
                })
                .collect(),
        })
        .expect("fixture trust");
        Self {
            keys,
            principals,
            verifier,
        }
    }

    fn sign(
        &self,
        index: usize,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> SignedLearningEvidenceV1 {
        let principal = &self.principals[index];
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("iteration-evidence:{index}")),
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: digest(b"iteration-objective"),
            authority_epoch: 3,
            issued_at: 20,
            expires_at: 90,
            payload_digest: digest(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }
}

fn envelope() -> IterationEnvelopeV1 {
    IterationEnvelopeV1 {
        envelope_id: id("iteration:bounded"),
        base_commit: digest(b"base-commit"),
        base_tree: digest(b"base-tree"),
        objective_digest: digest(b"iteration-objective"),
        grammar_digest: digest(b"mutation-grammar"),
        maximum_files: 10,
        maximum_diff_bytes: 1_024,
        maximum_candidates: 4,
        maximum_parallel_sandboxes: 2,
        expiry_unix_seconds: 100,
    }
}

fn parameter_submission(
    terminal: GeneratorCoverageTerminalV1,
) -> (SelfIterationParameterSubmissionV1, Trust) {
    let trust = Trust::new();
    let artifact = digest(b"artifact");
    let window = ProposalWindowV2 {
        window_id: id("window:iteration"),
        window_digest: digest(b"window"),
    };
    let mut profile = ParameterGeneratorProfileV3 {
        selected_artifact_digest: artifact,
        window: window.clone(),
        norm_layers: vec![LayerNormDenominatorV2 {
            layer_id: id("layer:1"),
            baseline_squared_l2_raw_q64: 1_u128 << 64,
        }],
        mutation_policy: build_parameter_mutation_policy_v1(
            id("policy:iteration"),
            digest(b"mutation-grammar"),
            artifact,
            window.clone(),
            vec![ParameterMutationRuleV1 {
                parameter_id: id("parameter:1"),
                layer_id: id("layer:1"),
                surface: ParameterMutationSurfaceV1::LearnableParameter,
                minimum_delta: FixedQ32::from_raw(-(1_i64 << 24)),
                maximum_delta: FixedQ32::from_raw(1_i64 << 24),
            }],
        )
        .expect("mutation policy"),
        update_scales: vec![FixedQ32::ONE, FixedQ32::from_raw(1_i64 << 31)],
        signals: vec![ParameterPlasticitySignalV3 {
            layer_id: id("layer:1"),
            parameter_id: id("parameter:1"),
            eligibility: FixedQ32::ONE,
            modulator: FixedQ32::ONE,
            learning_rate: FixedQ32::from_raw(1_i64 << 20),
            lower_bound: FixedQ32::from_raw(-(1_i64 << 24)),
            upper_bound: FixedQ32::from_raw(1_i64 << 24),
            evidence_digest: digest(b"signal-evidence"),
        }],
    };
    let gaps = match terminal {
        GeneratorCoverageTerminalV1::UpdateCandidates => Vec::new(),
        GeneratorCoverageTerminalV1::ZeroEligibleSignals => {
            profile.signals.clear();
            vec![GeneratorCoverageGapV1 {
                parameter_id: id("parameter:1"),
                reason: GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
                evidence_digest: digest(b"absent-owner-signal"),
            }]
        }
        GeneratorCoverageTerminalV1::PolicyDisabledUpdates => {
            profile.update_scales.clear();
            Vec::new()
        }
        GeneratorCoverageTerminalV1::NoAdmissibleUpdate => {
            profile.signals[0].learning_rate = FixedQ32::ONE;
            Vec::new()
        }
    };
    let generated = generate_parameter_candidates_v3(profile.clone()).expect("generated");
    let coverage = build_generator_coverage_receipt_v1(
        &profile,
        &generated,
        vec![id("parameter:1")],
        gaps,
        digest(b"owner-frontier"),
    )
    .expect("coverage");
    assert_eq!(coverage.terminal, terminal);
    let admission = PlasticityAdmissionEvidenceV1 {
        baseline_id: id("artifact:baseline"),
        objective_digest: digest(b"iteration-objective"),
        selected_artifact_digest: artifact,
        artifact_registry_binding: digest(b"artifact-binding"),
        artifact_registry_head_digest: digest(b"artifact-head"),
        qualification_evidence_head_digest: digest(b"qualification-head"),
        owner_evidence_set_digest: digest(b"owner-frontier"),
        generator_coverage_digest: coverage.coverage_digest,
        window,
        baseline_generation: generation(4),
        candidate_generation: generation(5),
        dataset_digest: digest(b"dataset"),
        update_rule_digest: digest(b"update"),
        modulator_digest: digest(b"modulator"),
        modulator_broadcast_digest: digest(b"broadcast"),
        eligibility_digest: digest(b"eligibility"),
        generator_digest: generated.generator_digest,
    };
    let no_change_attestation = match terminal {
        GeneratorCoverageTerminalV1::UpdateCandidates => None,
        _ => {
            let disposition = match terminal {
                GeneratorCoverageTerminalV1::ZeroEligibleSignals => {
                    ParameterPlasticityDispositionV1::ZeroEligibleSignals
                }
                GeneratorCoverageTerminalV1::PolicyDisabledUpdates => {
                    ParameterPlasticityDispositionV1::PolicyDisabledUpdates
                }
                _ => ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
            };
            Some(
                trust.sign(
                    2,
                    LearningEvidenceRoleV1::Evaluator,
                    &no_change_disposition_signing_payload_v1(&generated, &admission, disposition)
                        .expect("terminal payload"),
                ),
            )
        }
    };
    let mut request = ParameterPlasticityProductRequestV1 {
        proposal_id: id("proposal:pending-binding"),
        generator_profile: profile,
        generator_attestation: trust.sign(
            0,
            LearningEvidenceRoleV1::Generator,
            &parameter_generator_signing_payload_v3(&generated),
        ),
        admission_attestation: trust.sign(
            1,
            LearningEvidenceRoleV1::Observer,
            &plasticity_admission_signing_payload_v1(&admission),
        ),
        coverage_attestation: trust.sign(
            1,
            LearningEvidenceRoleV1::Observer,
            &generator_coverage_signing_payload_v1(&coverage),
        ),
        generated,
        coverage: coverage.clone(),
        admission,
        no_change_attestation,
        evaluations: Vec::new(),
        expected_registry_predecessor: Digest32::ZERO,
    };
    let envelope = envelope();
    request.proposal_id =
        parameter_iteration_proposal_id_v1(&envelope, &coverage, &request).expect("bound identity");
    (
        SelfIterationParameterSubmissionV1 {
            envelope,
            coverage,
            coverage_attestation: request.coverage_attestation.clone(),
            request,
            deadline_unix_seconds: 95,
        },
        trust,
    )
}

struct FileAnchor(File);
impl PlasticityAnchorCommitterV1 for FileAnchor {
    fn persist_anchor(
        &mut self,
        scope: Digest32,
        fence: u64,
        anchor: DurableRegistryAnchorV1,
    ) -> bool {
        let mut bytes = scope.as_array().to_vec();
        bytes.extend_from_slice(&fence.to_be_bytes());
        bytes.extend_from_slice(&anchor.sequence.to_be_bytes());
        bytes.extend_from_slice(anchor.frame_digest.as_array());
        self.0
            .seek(SeekFrom::Start(0))
            .and_then(|_| self.0.write_all(&bytes))
            .and_then(|_| self.0.sync_all())
            .is_ok()
    }
}

fn parameter_product(
    submission: &SelfIterationParameterSubmissionV1,
    trust: &Trust,
) -> ParameterPlasticityProductReceiptV1 {
    let mut writer = AnchoredPlasticityWriterV1::bootstrap_new(
        tempfile().expect("proposal registry"),
        digest(b"proposal-scope"),
        9,
        8,
    )
    .expect("writer");
    let mut anchor = FileAnchor(tempfile().expect("independent anchor"));
    propose_authenticated_parameter_plasticity_v1(
        submission.request.clone(),
        &trust.verifier,
        &mut writer,
        &mut anchor,
        50,
    )
    .expect("authenticated product")
}

fn topology_submission() -> (SelfIterationTopologySubmissionV1, Trust) {
    let trust = Trust::new();
    let artifact = digest(b"artifact");
    let window = ProposalWindowV2 {
        window_id: id("window:topology"),
        window_digest: digest(b"topology-window"),
    };
    let handoff = build_writer_handoff_plan_v1(
        id("module:adapter"),
        id("owner:old"),
        id("owner:new"),
        3,
        4,
        digest(b"source-store"),
        digest(b"migration"),
        digest(b"rollback"),
        digest(b"ack"),
    )
    .expect("handoff");
    let change = TopologyChangeV2 {
        module_id: id("module:adapter"),
        operation: TopologyOperationV2::Replace,
        predecessor_digest: Some(digest(b"old")),
        candidate_digest: Some(digest(b"new")),
        capability_typing_digest: digest(b"typing"),
        compatibility_plan_digest: digest(b"compatibility"),
        lesion_ablation_digest: digest(b"ablation"),
        resource_review_digest: digest(b"resource-review"),
        security_review_digest: digest(b"security-review"),
        migration_digest: handoff.migration_digest,
        rollback_digest: handoff.rollback_digest,
        writer_handoff_digest: handoff.plan_digest,
        evidence_digest: digest(b"topology-evidence"),
    };
    let mut request = TopologyPlasticityProductRequestV1 {
        proposal_id: id("topology:pending-binding"),
        proposer_generation_id: trust.principals[0].principal_id.clone(),
        selected_artifact_digest: artifact,
        window: window.clone(),
        baseline_generation: generation(4),
        candidate_generation: generation(5),
        rollback_predecessor_digest: artifact,
        changes: vec![change],
        handoffs: vec![handoff],
        admission: TopologyAdmissionEvidenceV1 {
            baseline_id: id("artifact:baseline"),
            objective_digest: digest(b"iteration-objective"),
            selected_artifact_digest: artifact,
            artifact_registry_head_digest: digest(b"artifact-head"),
            qualification_evidence_head_digest: digest(b"qualification-head"),
            window,
            baseline_generation: generation(4),
            candidate_generation: generation(5),
            generation_digest: Digest32::ZERO,
            evaluation_receipt_digest: digest(b"topology-evaluation"),
        },
        generator_attestation: trust.sign(0, LearningEvidenceRoleV1::Generator, b"unbound"),
        observer_attestation: trust.sign(1, LearningEvidenceRoleV1::Observer, b"unbound"),
        evaluator_attestation: trust.sign(2, LearningEvidenceRoleV1::Evaluator, b"unbound"),
        expected_registry_predecessor: Digest32::ZERO,
    };
    let payload = topology_generation_signing_payload_v1(&request).expect("generation payload");
    request.admission.generation_digest = digest(&payload);
    request.generator_attestation = trust.sign(0, LearningEvidenceRoleV1::Generator, &payload);
    request.observer_attestation = trust.sign(
        1,
        LearningEvidenceRoleV1::Observer,
        &topology_admission_signing_payload_v1(&request.admission),
    );
    request.evaluator_attestation = trust.sign(
        2,
        LearningEvidenceRoleV1::Evaluator,
        &topology_evaluation_signing_payload_v1(&request.admission),
    );
    let envelope = envelope();
    request.proposal_id =
        topology_iteration_proposal_id_v1(&envelope, &request).expect("bound topology identity");
    (
        SelfIterationTopologySubmissionV1 {
            envelope,
            request,
            deadline_unix_seconds: 95,
        },
        trust,
    )
}

#[test]
fn current_product_coverage_and_attestation_must_match_submission() {
    let (valid, _) = parameter_submission(GeneratorCoverageTerminalV1::ZeroEligibleSignals);
    validate_self_iteration_parameter_bindings_v1(&valid, 50).expect("valid current binding");
    let mut changed = valid.clone();
    changed.coverage.owner_frontier_digest = digest(b"other-frontier");
    assert!(matches!(
        validate_self_iteration_parameter_bindings_v1(&changed, 50),
        Err(SelfIterationPlasticityErrorV1::Binding("product coverage"))
    ));
    let mut changed = valid;
    changed.coverage_attestation.evidence_id = id("evidence:other");
    assert!(matches!(
        validate_self_iteration_parameter_bindings_v1(&changed, 50),
        Err(SelfIterationPlasticityErrorV1::Binding("product coverage"))
    ));
}

#[test]
fn candidate_budgets_and_exclusive_deadlines_apply_before_product_work() {
    let (mut parameter, _) = parameter_submission(GeneratorCoverageTerminalV1::UpdateCandidates);
    assert_eq!(parameter.request.generated.candidates.len(), 3);
    validate_self_iteration_parameter_bindings_v1(&parameter, 50)
        .expect("budget permits complete set");
    parameter.envelope.maximum_candidates = 2;
    assert!(matches!(
        validate_self_iteration_parameter_bindings_v1(&parameter, 50),
        Err(SelfIterationPlasticityErrorV1::CandidateBudgetExceeded)
    ));
    let (mut topology, _) = topology_submission();
    validate_self_iteration_topology_bindings_v1(&topology, 50).expect("topology binding");
    topology.envelope.maximum_candidates = 1;
    assert!(matches!(
        validate_self_iteration_topology_bindings_v1(&topology, 50),
        Err(SelfIterationPlasticityErrorV1::CandidateBudgetExceeded)
    ));
    let (parameter, _) = parameter_submission(GeneratorCoverageTerminalV1::ZeroEligibleSignals);
    assert!(matches!(
        validate_self_iteration_parameter_bindings_v1(&parameter, 95),
        Err(SelfIterationPlasticityErrorV1::Expired)
    ));
}

#[test]
fn identities_bind_signed_admission_frontiers() {
    let (parameter, _) = parameter_submission(GeneratorCoverageTerminalV1::ZeroEligibleSignals);
    let mut changed = parameter.request.clone();
    changed.admission.artifact_registry_head_digest = digest(b"other-artifact-head");
    assert_ne!(
        parameter.request.proposal_id,
        parameter_iteration_proposal_id_v1(&parameter.envelope, &parameter.coverage, &changed)
            .expect("changed identity")
    );
    let (topology, _) = topology_submission();
    let mut changed = topology.request.clone();
    changed.admission.qualification_evidence_head_digest = digest(b"other-evidence-head");
    assert_ne!(
        topology.request.proposal_id,
        topology_iteration_proposal_id_v1(&topology.envelope, &changed).expect("changed identity")
    );
}

#[test]
fn all_no_update_terminals_finalize_actual_authenticated_products() {
    for (coverage_terminal, expected) in [
        (
            GeneratorCoverageTerminalV1::NoAdmissibleUpdate,
            SelfIterationPlasticityTerminalV1::NoAdmissibleParameterUpdate,
        ),
        (
            GeneratorCoverageTerminalV1::ZeroEligibleSignals,
            SelfIterationPlasticityTerminalV1::ZeroEligibleSignals,
        ),
        (
            GeneratorCoverageTerminalV1::PolicyDisabledUpdates,
            SelfIterationPlasticityTerminalV1::PolicyDisabledUpdates,
        ),
    ] {
        let (submission, trust) = parameter_submission(coverage_terminal);
        authenticate_self_iteration_parameter_v1(&submission, &trust.verifier, 50)
            .expect("current independent observer");
        let product = parameter_product(&submission, &trust);
        let receipt = finalize_self_iteration_parameter_receipt_v1(
            &submission,
            &product,
            &trust.verifier,
            /*admitted_at*/ 50,
        )
        .expect("matching product receipt");
        assert_eq!(receipt.terminal, expected);
        assert_eq!(receipt.registry_sequence, 1);
        assert_eq!(
            receipt.registry_frame_digest,
            product.committed_registry_anchor.frame_digest
        );
        assert!(!receipt.receipt_digest.is_zero());
    }
}

#[test]
fn parameter_finalizer_rejects_same_identity_with_changed_product_binding() {
    let (submission, trust) =
        parameter_submission(GeneratorCoverageTerminalV1::ZeroEligibleSignals);
    let product = parameter_product(&submission, &trust);
    for case in 0..5 {
        let mut changed = product.clone();
        match case {
            0 => changed.committed_registry_anchor.sequence += 1,
            1 => {
                changed.coverage_authentication_digest =
                    digest(b"unrelated-coverage-authentication")
            }
            2 => changed.coverage_digest = digest(b"unrelated-coverage"),
            3 => changed.composition_digest = digest(b"unrelated-composition"),
            _ => changed.disposition = ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
        }
        assert!(
            finalize_self_iteration_parameter_receipt_v1(
                &submission,
                &changed,
                &trust.verifier,
                /*admitted_at*/ 50
            )
            .is_err(),
            "binding case {case}"
        );
    }
}

#[test]
fn topology_finalizer_checks_governed_product_and_committed_anchor() {
    let (submission, trust) = topology_submission();
    let mut registry = DurableTopologyProposalRegistryV1::bootstrap_empty(
        tempfile().expect("topology registry"),
        digest(b"topology-scope"),
        9,
        8,
    )
    .expect("topology registry");
    let product = propose_authenticated_topology_plasticity_v1(
        submission.request.clone(),
        &trust.verifier,
        &mut registry,
        50,
    )
    .expect("authenticated topology product");
    let receipt = finalize_self_iteration_topology_receipt_v1(&submission, &product)
        .expect("matching topology receipt");
    assert_eq!(
        receipt.terminal,
        SelfIterationPlasticityTerminalV1::TopologyCandidatesAppended
    );
    assert_eq!(registry.record_count(), Ok(1));
    let mut changed = product.clone();
    changed.next_registry_anchor.frame_digest = digest(b"other-anchor");
    assert!(finalize_self_iteration_topology_receipt_v1(&submission, &changed).is_err());
    let mut changed = product;
    changed.governed.proposal.candidate_generation = generation(6);
    assert!(finalize_self_iteration_topology_receipt_v1(&submission, &changed).is_err());
}

#[test]
fn coverage_authentication_and_required_no_change_witness_are_preserved() {
    let (submission, trust) =
        parameter_submission(GeneratorCoverageTerminalV1::ZeroEligibleSignals);
    let mut changed = submission.clone();
    changed.request.no_change_attestation = None;
    assert!(matches!(
        validate_self_iteration_parameter_bindings_v1(&changed, 50),
        Err(SelfIterationPlasticityErrorV1::Binding(
            "dedicated no-update terminal"
        ))
    ));
    let mut changed = submission;
    changed.coverage_attestation.signature[0] ^= 1;
    changed.request.coverage_attestation = changed.coverage_attestation.clone();
    assert!(matches!(
        authenticate_self_iteration_parameter_v1(&changed, &trust.verifier, 50),
        Err(SelfIterationPlasticityErrorV1::CoverageEvidence(_))
    ));
}

#[test]
fn parameter_finalizer_binds_the_complete_same_evaluator_attestation() {
    let (submission, trust) =
        parameter_submission(GeneratorCoverageTerminalV1::ZeroEligibleSignals);
    let product = parameter_product(&submission, &trust);
    let mut second_submission = submission.clone();
    let second_attestation = second_submission
        .request
        .no_change_attestation
        .as_mut()
        .expect("original no-change attestation");
    second_attestation.evidence_id = id("iteration-evidence:second-valid-evaluator");
    second_attestation.signature = trust.keys[2]
        .sign(&second_attestation.signing_bytes())
        .to_bytes();
    let second_product = parameter_product(&second_submission, &trust);

    assert_eq!(
        submission.request.proposal_id,
        second_submission.request.proposal_id
    );
    assert_eq!(
        product.proposal.evaluator_id,
        second_product.proposal.evaluator_id
    );
    assert_ne!(product.evaluation_digest, second_product.evaluation_digest);
    assert_ne!(
        product.composition_digest,
        second_product.composition_digest
    );
    finalize_self_iteration_parameter_receipt_v1(
        &submission,
        &product,
        &trust.verifier,
        /*admitted_at*/ 50,
    )
    .expect("original product matches its full evaluator input");
    finalize_self_iteration_parameter_receipt_v1(
        &second_submission,
        &second_product,
        &trust.verifier,
        /*admitted_at*/ 50,
    )
    .expect("second independently valid product matches its full evaluator input");
    assert!(matches!(
        finalize_self_iteration_parameter_receipt_v1(
            &second_submission,
            &product,
            &trust.verifier,
            /*admitted_at*/ 50,
        ),
        Err(SelfIterationPlasticityErrorV1::Binding(
            "parameter product receipt"
        )),
    ));
    assert!(matches!(
        finalize_self_iteration_parameter_receipt_v1(
            &submission,
            &second_product,
            &trust.verifier,
            /*admitted_at*/ 50,
        ),
        Err(SelfIterationPlasticityErrorV1::Binding(
            "parameter product receipt"
        )),
    ));
}

#[test]
fn envelope_and_proposal_identity_bind_every_frozen_context() {
    let (parameter, _trust) =
        parameter_submission(GeneratorCoverageTerminalV1::ZeroEligibleSignals);
    let first = iteration_envelope_digest_v1(&parameter.envelope).expect("envelope");
    let mut changed_envelope = parameter.envelope.clone();
    changed_envelope.base_tree = digest(b"other-tree");
    assert_ne!(
        first,
        iteration_envelope_digest_v1(&changed_envelope).expect("changed envelope")
    );

    let mut changed_request = parameter.request.clone();
    changed_request.admission.candidate_generation = generation(/*value*/ 6);
    assert_ne!(
        parameter.request.proposal_id,
        parameter_iteration_proposal_id_v1(
            &parameter.envelope,
            &parameter.coverage,
            &changed_request,
        )
        .expect("changed generation")
    );
}

#[test]
fn topology_identity_binds_the_control_engineering_grammar() {
    let (topology, _trust) = topology_submission();
    let mut changed_envelope = topology.envelope.clone();
    changed_envelope.grammar_digest = digest(b"other-grammar");
    assert_ne!(
        topology.request.proposal_id,
        topology_iteration_proposal_id_v1(&changed_envelope, &topology.request)
            .expect("changed grammar")
    );
}
