use codex_hepta_intelligence_eval::CrossFoldPartitionV1;
use codex_hepta_intelligence_eval::CrossFoldPlanV1;
use codex_hepta_intelligence_eval::EvaluationClaimScopeV1;
use codex_hepta_intelligence_eval::EvaluationDirectionV1;
use codex_hepta_intelligence_eval::MetricContractV1;
use codex_hepta_intelligence_eval::MetricRoleContractV2;
use codex_hepta_intelligence_eval::MetricRoleV2;
use codex_hepta_intelligence_eval::ProductQualificationContextV1;
use codex_hepta_intelligence_eval::ProductTimingEvidenceV1;
use codex_hepta_intelligence_eval::SignedEvaluationEvidenceV1;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[path = "intelligence_qualification_test_support.rs"]
mod qualification_support;
use codex_hepta_intelligence_eval::evaluation_signing_payload_v2;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap()
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn principal(
    name: &str,
    credential: &str,
    key: &SigningKey,
    scope: Digest32,
    now: u64,
) -> AuthenticatedPrincipalV1 {
    AuthenticatedPrincipalV1 {
        principal_id: id(name),
        credential_chain_digest: digest(credential),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        scope_digest: scope,
        authority_epoch: 11,
        authenticated_at: now - 100,
        expires_at: now + 60_000,
    }
}

fn fold(index: u8) -> CrossFoldPartitionV1 {
    CrossFoldPartitionV1 {
        fold_id: id(&format!("fold-{index}")),
        training_principals: vec![id(&format!("train-principal-{index}"))],
        training_episodes: vec![id(&format!("train-episode-{index}"))],
        training_windows: vec![id(&format!("train-window-{index}"))],
        holdout_principals: vec![id(&format!("holdout-principal-{index}"))],
        holdout_episodes: vec![id(&format!("holdout-episode-{index}"))],
        holdout_windows: vec![id(&format!("holdout-window-{index}"))],
        model_digest: digest(&format!("model-{index}")),
        predictions_digest: digest(&format!("predictions-{index}")),
    }
}

fn sign(
    verifier: &LearningEvidenceVerifierV1,
    principal: &AuthenticatedPrincipalV1,
    key: &SigningKey,
    role: LearningEvidenceRoleV1,
    objective_digest: Digest32,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id(&format!("{}-evidence", principal.principal_id)),
        principal_id: principal.principal_id.clone(),
        role,
        trust_digest: verifier.trust_digest(),
        scope_digest: principal.scope_digest,
        objective_digest,
        authority_epoch: 11,
        issued_at: principal.authenticated_at + 10,
        expires_at: principal.expires_at - 10,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    evidence.signature = key.sign(&evidence.signing_bytes()).to_bytes();
    evidence
}

use super::evaluation::*;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intelligence::CurrentOwnerStateV1;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_types::Generation;
use std::sync::Arc;

fn activate(trust: LearningEvidenceTrustV1, now: u64) -> ActivatedLearningTrustV1 {
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: trust.scope_digest,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 200,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("distribution"),
            generation: 1,
            effective_at: now - 100,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 150,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(&distribution.signing_bytes().unwrap())
        .to_bytes();
    activate_learning_trust(&root, distribution, /*previous*/ None, now).unwrap()
}

fn fixture_evaluator_key() -> SigningKey {
    SigningKey::from_bytes(&[47; 32])
}

pub(super) fn fixture_evaluator_key_digest() -> Digest32 {
    Digest32::of_bytes(&fixture_evaluator_key().verifying_key().to_bytes())
}

pub(super) fn evidence_fixture(
    binding: &AgentdEvaluationBindingV1,
    now: u64,
) -> (ActivatedLearningTrustV1, AgentdSignedEvaluationV1) {
    evidence_fixture_with_publication(binding, now, digest("agentd-evaluation-publication"))
}

fn evidence_fixture_with_publication(
    binding: &AgentdEvaluationBindingV1,
    now: u64,
    publication_namespace: Digest32,
) -> (ActivatedLearningTrustV1, AgentdSignedEvaluationV1) {
    let objective_digest = binding.objective_digest;
    let dataset_digest = digest("dataset");
    let estimand_digest = digest("qualification-estimand");
    let scope_digest = digest("shared-learning-scope");
    let generator_key = SigningKey::from_bytes(&[31; 32]);
    let evaluator_key = fixture_evaluator_key();
    let generator = principal(
        "generator",
        "generator-credential",
        &generator_key,
        scope_digest,
        now,
    );
    let evaluator = principal(
        "evaluator",
        "evaluator-credential",
        &evaluator_key,
        scope_digest,
        now,
    );

    let roles = vec![MetricRoleContractV2 {
        metric_id: id("task-utility"),
        role: MetricRoleV2::PrimarySuperiority {
            minimum_improvement: FixedQ32::from_raw(/*raw*/ 5),
        },
    }];
    let (runner, temporal) = qualification_support::evaluate(
        CrossFoldPlanV1 {
            plan_id: id("qualification-plan"),
            claim_scope: EvaluationClaimScopeV1::Qualification,
            candidate_id: binding.selected_candidate_id.clone(),
            baseline_id: id("baseline"),
            objective_digest,
            dataset_digest,
            estimand_digest,
            metric_contracts: vec![MetricContractV1 {
                metric_id: id("task-utility"),
                direction: EvaluationDirectionV1::Maximize,
                safety_floor: Some(FixedQ32::from_raw(/*raw*/ 80)),
            }],
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            folds: vec![fold(/*index*/ 1), fold(/*index*/ 2)],
            final_holdout_window_id: id("holdout-window-2"),
            final_holdout_digest: digest("final-holdout"),
        },
        roles.clone(),
        vec![id("snapshot-1")],
        vec![id("holdout-window-2")],
    );

    let context = ProductQualificationContextV1 {
        generator: generator.clone(),
        evaluator: evaluator.clone(),
        retention_receipt_digests: Vec::new(),
        unlearning_receipt_digest: Digest32::ZERO,
    };
    let bundle = runner.qualification_bundle(&temporal, &context).unwrap();

    let trust_definition = LearningEvidenceTrustV1 {
        scope_digest,
        objective_digest,
        authority_epoch: 11,
        signers: vec![
            TrustedLearningSignerV1 {
                principal: generator.clone(),
                controller_id: generator.principal_id.clone(),
                verifying_key: generator_key.verifying_key().to_bytes(),
                roles: vec![LearningEvidenceRoleV1::Generator],
                revoked_at: None,
            },
            TrustedLearningSignerV1 {
                principal: evaluator.clone(),
                controller_id: evaluator.principal_id.clone(),
                verifying_key: evaluator_key.verifying_key().to_bytes(),
                roles: vec![LearningEvidenceRoleV1::Evaluator],
                revoked_at: None,
            },
        ],
    };
    let trust = activate(trust_definition, now);
    let verifier = trust.verifier();

    let payload = evaluation_signing_payload_v2(&bundle, &roles).unwrap();
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: sign(
            verifier,
            &generator,
            &generator_key,
            LearningEvidenceRoleV1::Generator,
            objective_digest,
            bundle.frozen_plan.plan_digest.as_array(),
        ),
        evaluator_bundle: sign(
            verifier,
            &evaluator,
            &evaluator_key,
            LearningEvidenceRoleV1::Evaluator,
            objective_digest,
            &payload,
        ),
    };

    let qualification = runner
        .qualify_and_persist(
            &temporal,
            &context,
            &evidence,
            ProductTimingEvidenceV1::Qualification,
            verifier,
            now,
            &mut qualification_support::Sink(publication_namespace),
        )
        .unwrap();
    assert_eq!(
        qualification.decision.decision.disposition,
        codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1::EligibleForIndependentSelection,
    );
    let payload =
        intelligence_evaluation_binding_payload_v2(binding, &evidence, &qualification).unwrap();
    let use_attestation = sign(
        verifier,
        &evaluator,
        &evaluator_key,
        LearningEvidenceRoleV1::Evaluator,
        objective_digest,
        &payload,
    );
    (
        trust,
        AgentdSignedEvaluationV1 {
            qualification,
            bundle,
            roles,
            evidence,
            use_attestation,
        },
    )
}

fn binding() -> AgentdEvaluationBindingV1 {
    AgentdEvaluationBindingV1 {
        run_id: id("run"),
        objective_digest: digest("objective"),
        snapshot_digest: digest("snapshot"),
        context_receipt_digest: digest("context"),
        candidate_set_digest: digest("candidate-set"),
        selected_candidate_id: id("candidate"),
    }
}

fn input(binding: &AgentdEvaluationBindingV1) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: binding.run_id.clone(),
        objective_digest: binding.objective_digest,
        snapshot_digest: binding.snapshot_digest,
        predecessor_digest: binding.context_receipt_digest,
        candidate_set_digest: binding.candidate_set_digest,
        budget_micros: 10_000_000,
        stage: CanonicalStageV1::EvaluationAdmitted,
    }
}

fn session(binding: &AgentdEvaluationBindingV1, now: u64) -> AgentdEvaluationSessionV1 {
    let (trust, signed) = evidence_fixture(binding, now);
    AgentdEvaluationSessionV1 {
        run_id: binding.run_id.clone(),
        current_owner: CurrentOwnerStateV1 {
            owner_id: id("learning.eval"),
            generation: Generation::new(/*value*/ 7).unwrap(),
            implementation_digest: digest("eval-code"),
            key_digest: signed.bundle.evaluator.signing_key_digest,
            key_epoch: 1,
            authority_epoch: 11,
            revocation_frontier_digest: digest("frontier"),
        },
        trust: Arc::new(trust),
        signed,
    }
}

#[test]
fn signed_candidate_passes_only_with_bound_owner_run_context_and_root_trust() {
    let binding = binding();
    let receipt = session(&binding, /*now*/ 1_000)
        .evaluate(
            &input(&binding),
            &binding.selected_candidate_id,
            /*now*/ 1_000,
        )
        .unwrap();
    assert!(!receipt.is_zero());
}

#[test]
fn signed_use_rejects_context_snapshot_candidate_set_and_run_substitution() {
    let binding = binding();
    for field in 0..5 {
        let mut changed = input(&binding);
        match field {
            0 => changed.run_id = id("other-run"),
            1 => changed.predecessor_digest = digest("other-context"),
            2 => changed.snapshot_digest = digest("other-snapshot"),
            3 => changed.candidate_set_digest = digest("other-set"),
            _ => changed.objective_digest = digest("other-objective"),
        }
        assert!(
            session(&binding, /*now*/ 1_000)
                .evaluate(&changed, &binding.selected_candidate_id, /*now*/ 1_000)
                .is_err()
        );
    }
    assert!(
        session(&binding, /*now*/ 1_000)
            .evaluate(&input(&binding), &id("other-action"), /*now*/ 1_000)
            .is_err()
    );
}

#[test]
fn evaluator_key_epoch_expiry_and_signed_metrics_are_not_self_asserted() {
    let binding = binding();
    let mut changed = session(&binding, /*now*/ 1_000);
    changed.current_owner.key_digest = digest("different-key");
    assert!(
        changed
            .evaluate(
                &input(&binding),
                &binding.selected_candidate_id,
                /*now*/ 1_000
            )
            .is_err()
    );
    let mut changed = session(&binding, /*now*/ 1_000);
    changed.current_owner.authority_epoch += 1;
    assert!(
        changed
            .evaluate(
                &input(&binding),
                &binding.selected_candidate_id,
                /*now*/ 1_000
            )
            .is_err()
    );
    assert!(
        session(&binding, /*now*/ 1_000)
            .evaluate(
                &input(&binding),
                &binding.selected_candidate_id,
                /*now*/ 62_000
            )
            .is_err()
    );
    let mut changed = session(&binding, /*now*/ 1_000);
    changed.signed.bundle.metrics[0].candidate.lower = FixedQ32::ZERO;
    assert!(
        changed
            .evaluate(
                &input(&binding),
                &binding.selected_candidate_id,
                /*now*/ 1_000
            )
            .is_err()
    );
    let mut changed = session(&binding, /*now*/ 1_000);
    changed.signed.use_attestation.signature[0] ^= 1;
    assert!(
        changed
            .evaluate(
                &input(&binding),
                &binding.selected_candidate_id,
                /*now*/ 1_000
            )
            .is_err()
    );
}
#[test]
fn independently_resigned_metrics_cannot_replace_the_qualified_estimator_evidence() {
    let binding = binding();
    let mut changed = session(&binding, /*now*/ 1_000);
    changed.signed.bundle.metrics[0].candidate.upper = FixedQ32::from_raw(
        /*raw*/ changed.signed.bundle.metrics[0].candidate.upper.raw() + 1,
    );
    let key = SigningKey::from_bytes(&[47; 32]);
    changed.signed.evidence.evaluator_bundle = sign(
        changed.trust.verifier(),
        &changed.signed.bundle.evaluator,
        &key,
        LearningEvidenceRoleV1::Evaluator,
        binding.objective_digest,
        &evaluation_signing_payload_v2(&changed.signed.bundle, &changed.signed.roles).unwrap(),
    );
    let use_payload = intelligence_evaluation_binding_payload_v2(
        &binding,
        &changed.signed.evidence,
        &changed.signed.qualification,
    )
    .unwrap();
    changed.signed.use_attestation = sign(
        changed.trust.verifier(),
        &changed.signed.bundle.evaluator,
        &key,
        LearningEvidenceRoleV1::Evaluator,
        binding.objective_digest,
        &use_payload,
    );
    assert!(matches!(
        changed.evaluate(
            &input(&binding),
            &binding.selected_candidate_id,
            /*now*/ 1_000
        ),
        Err(AgentdIntelligenceEvaluationError::Qualification(
            codex_hepta_intelligence_eval::ProductEvaluationError::Binding(
                "qualification use evidence"
            )
        ))
    ));
}

#[test]
fn current_use_attestation_binds_the_exact_sealed_publication() {
    let binding = binding();
    let mut original = session(&binding, /*now*/ 1_000);
    let (_, other_publication) = evidence_fixture_with_publication(
        &binding,
        /*now*/ 1_000,
        digest("another-publication"),
    );
    assert_eq!(
        original.signed.qualification.decision,
        other_publication.qualification.decision
    );
    assert_ne!(
        original.signed.qualification.publication_digest,
        other_publication.qualification.publication_digest,
    );
    original.signed.qualification = other_publication.qualification.clone();
    assert!(matches!(
        original.evaluate(
            &input(&binding),
            &binding.selected_candidate_id,
            /*now*/ 1_000
        ),
        Err(AgentdIntelligenceEvaluationError::Evidence(_))
    ));

    // The same publication is usable with its own exact current-use signature.
    let mut correctly_bound = session(&binding, /*now*/ 1_000);
    correctly_bound.signed = other_publication;
    assert!(
        correctly_bound
            .evaluate(
                &input(&binding),
                &binding.selected_candidate_id,
                /*now*/ 1_000,
            )
            .is_ok()
    );
}
