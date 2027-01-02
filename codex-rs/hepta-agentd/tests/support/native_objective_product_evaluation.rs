//! Existing signed evaluator fixture data, now bound to the actual published run.
//! Copied from the original owner fixture; no evaluation or dispatch authority is minted.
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

#[path = "../../src/intelligence_qualification_test_support.rs"]
mod qualification_support;

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned())
        .unwrap_or_else(|error| panic!("called `Result::unwrap()` on an `Err` value: {error:?}"))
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

use codex_hepta_agentd::AgentdEvaluationBindingV1;
use codex_hepta_agentd::AgentdSignedEvaluationV1;
use codex_hepta_agentd::intelligence_evaluation_binding_payload_v2;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::activate_learning_trust;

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
        .sign(&distribution.signing_bytes().unwrap_or_else(|error| {
            panic!("called `Result::unwrap()` on an `Err` value: {error:?}")
        }))
        .to_bytes();
    activate_learning_trust(&root, distribution, None, now)
        .unwrap_or_else(|error| panic!("called `Result::unwrap()` on an `Err` value: {error:?}"))
}

fn fixture_evaluator_key() -> SigningKey {
    SigningKey::from_bytes(&[47; 32])
}

pub(super) fn fixture_evaluator_key_digest() -> Digest32 {
    Digest32::of_bytes(&fixture_evaluator_key().verifying_key().to_bytes())
}

pub(super) fn trust_fixture(objective_digest: Digest32, now: u64) -> ActivatedLearningTrustV1 {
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

    let trust_definition = LearningEvidenceTrustV1 {
        scope_digest,
        objective_digest,
        authority_epoch: 11,
        signers: vec![
            TrustedLearningSignerV1 {
                principal: generator.clone(),
                controller_id: generator.principal_id,
                verifying_key: generator_key.verifying_key().to_bytes(),
                roles: vec![LearningEvidenceRoleV1::Generator],
                revoked_at: None,
            },
            TrustedLearningSignerV1 {
                principal: evaluator.clone(),
                controller_id: evaluator.principal_id,
                verifying_key: evaluator_key.verifying_key().to_bytes(),
                roles: vec![LearningEvidenceRoleV1::Evaluator],
                revoked_at: None,
            },
        ],
    };
    activate(trust_definition, now)
}

pub(super) fn evidence_fixture(
    binding: &AgentdEvaluationBindingV1,
    now: u64,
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
            minimum_improvement: FixedQ32::from_raw(5),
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
                safety_floor: Some(FixedQ32::from_raw(80)),
            }],
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            folds: vec![fold(1), fold(2)],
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
    let bundle = runner
        .qualification_bundle(&temporal, &context)
        .unwrap_or_else(|error| panic!("qualified fixture bundle failed: {error:?}"));

    let trust = trust_fixture(objective_digest, now);
    let verifier = trust.verifier();

    let payload = evaluation_signing_payload_v2(&bundle, &roles)
        .unwrap_or_else(|error| panic!("called `Result::unwrap()` on an `Err` value: {error:?}"));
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

    // Use the same synthetic observation/CAS fixture as the existing owner tests.
    // The production runner validates and binds this qualification publication;
    // the test sink supplies no production evaluation or dispatch authority.
    let qualification = runner
        .qualify_and_persist(
            &temporal,
            &context,
            &evidence,
            ProductTimingEvidenceV1::Qualification,
            verifier,
            now,
            &mut qualification_support::Sink(digest("agentd-evaluation-publication")),
        )
        .unwrap_or_else(|error| panic!("qualified fixture publication failed: {error:?}"));
    assert_eq!(
        qualification.decision.decision.disposition,
        codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1::EligibleForIndependentSelection,
    );
    assert!(!qualification.decision.decision.authority.grants_any());
    let payload = intelligence_evaluation_binding_payload_v2(binding, &evidence, &qualification)
        .unwrap_or_else(|error| panic!("qualified fixture use binding failed: {error:?}"));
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
