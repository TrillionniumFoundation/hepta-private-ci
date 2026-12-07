//! Cryptographic purpose/currentness tests only. These fixtures are not model
//! measurements and never construct a BoundedExecutionQualificationV1.

use super::*;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn protocol_fixture() -> (BoundedExecutionEvaluationSessionV1, CanonicalPortInputV1) {
    let key = SigningKey::from_bytes(&[83; 32]);
    let root_key = SigningKey::from_bytes(&[85; 32]);
    let binding = BoundedExecutionUseBindingV1 {
        qualification_digest: digest("protocol-only-qualification"),
        objective_class: digest("protocol-only-class"),
        registered_episode: "registered/0".into(),
        run_id: id("run"),
        objective_digest: digest("objective"),
        snapshot_digest: digest("snapshot"),
        context_digest: digest("context"),
        candidate_set_digest: digest("candidates"),
        selected_candidate: id("program.left"),
        policy_disposition: BoundedPolicyDispositionV1::Selected,
        policy_request_digest: digest("request"),
        prediction_digest: digest("actual-source-reference"),
        policy_generation: 1,
        body_generation: 2,
        evaluator_generation: 3,
        authority_epoch: 11,
        issued_at: 900,
        expires_at: 2000,
    };
    let principal = AuthenticatedPrincipalV1 {
        principal_id: id("protocol-evaluator"),
        credential_chain_digest: digest("credential"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        scope_digest: digest("scope"),
        authority_epoch: 11,
        authenticated_at: 800,
        expires_at: 3000,
    };
    let trust = LearningEvidenceTrustV1 {
        scope_digest: principal.scope_digest,
        objective_digest: binding.objective_digest,
        authority_epoch: 11,
        signers: vec![TrustedLearningSignerV1 {
            principal: principal.clone(),
            controller_id: principal.principal_id.clone(),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![LearningEvidenceRoleV1::Evaluator],
            revoked_at: None,
        }],
    };
    let root = LearningTrustRootV1 {
        root_id: id("protocol-root"),
        scope_digest: principal.scope_digest,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 700,
        expires_at: 4000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("protocol-distribution"),
            generation: 1,
            effective_at: 800,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: 750,
        expires_at: 3000,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(&distribution.signing_bytes().unwrap())
        .to_bytes();
    let trust = activate_learning_trust(
        &root,
        distribution,
        /*previous*/ None,
        /*now*/ 1000,
    )
    .unwrap();
    let mut evaluator_evidence = SignedLearningEvidenceV1 {
        evidence_id: id("protocol-readiness-use"),
        principal_id: principal.principal_id,
        role: LearningEvidenceRoleV1::Evaluator,
        trust_digest: trust.verifier().trust_digest(),
        scope_digest: principal.scope_digest,
        objective_digest: binding.objective_digest,
        authority_epoch: 11,
        issued_at: 900,
        expires_at: 2000,
        payload_digest: Digest32::of_bytes(&binding.signing_bytes().unwrap()),
        signature: [0; 64],
    };
    evaluator_evidence.signature = key.sign(&evaluator_evidence.signing_bytes()).to_bytes();
    let input = CanonicalPortInputV1 {
        run_id: binding.run_id.clone(),
        objective_digest: binding.objective_digest,
        snapshot_digest: binding.snapshot_digest,
        predecessor_digest: binding.context_digest,
        candidate_set_digest: binding.candidate_set_digest,
        budget_micros: 1000000,
        stage: CanonicalStageV1::EvaluationAdmitted,
    };
    let session = BoundedExecutionEvaluationSessionV1 {
        qualification_digest: binding.qualification_digest,
        objective_class: binding.objective_class,
        current_owner: CurrentOwnerStateV1 {
            owner_id: id("learning.eval"),
            generation: Generation::new(3).unwrap(),
            implementation_digest: digest("implementation"),
            key_digest: principal.signing_key_digest,
            key_epoch: 1,
            authority_epoch: 11,
            revocation_frontier_digest: digest("frontier"),
        },
        trust: Arc::new(trust),
        signed: SignedBoundedExecutionReadinessV1 {
            binding,
            evaluator_evidence,
        },
    };
    (session, input)
}

#[test]
fn bounded_readiness_requires_exact_current_signed_use() {
    let (session, input) = protocol_fixture();
    assert!(
        !session
            .evaluate(&input, &id("program.left"), /*now*/ 1000)
            .unwrap()
            .is_zero()
    );
    for case in 0..15 {
        let (mut session, mut input) = protocol_fixture();
        let mut now = 1000;
        let mut candidate = id("program.left");
        match case {
            0 => input.run_id = id("other-run"),
            1 => input.objective_digest = digest("other-objective"),
            2 => input.snapshot_digest = digest("other-snapshot"),
            3 => input.predecessor_digest = digest("other-context"),
            4 => input.candidate_set_digest = digest("other-candidates"),
            5 => candidate = id("program.right"),
            6 => session.current_owner.generation = Generation::new(4).unwrap(),
            7 => session.current_owner.authority_epoch = 12,
            8 => session.current_owner.key_digest = digest("different-key"),
            9 => now = 2000,
            10 => session.signed.evaluator_evidence.signature[0] ^= 1,
            11 => session.signed.binding.prediction_digest = digest("substituted-source"),
            12 => session.signed.binding.policy_generation = 2,
            13 => session.qualification_digest = digest("substituted-qualification"),
            14 => session.signed.evaluator_evidence.role = LearningEvidenceRoleV1::Generator,
            _ => unreachable!(),
        }
        assert!(
            session.evaluate(&input, &candidate, now).is_err(),
            "accepted changed binding {case}"
        );
    }
}

#[test]
fn bounded_readiness_signature_cannot_authenticate_an_independent_selection_payload() {
    let (session, _) = protocol_fixture();
    let mut wrong_purpose = b"hepta.agentd.evaluation-use.v1\0".to_vec();
    wrong_purpose.extend_from_slice(&session.signed.binding.signing_bytes().unwrap());
    assert!(
        session
            .trust
            .verifier()
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                &session.signed.evaluator_evidence,
                &wrong_purpose,
                /*now*/ 1000
            )
            .is_err()
    );
    let mut binding = session.signed.binding;
    binding.expires_at = binding.issued_at + 300001;
    assert!(binding.signing_bytes().is_err());
}

#[test]
fn signed_low_confidence_scope_cannot_admit_the_qualified_program() {
    let (mut session, input) = protocol_fixture();
    session.signed.binding.policy_disposition = BoundedPolicyDispositionV1::LowConfidenceSlowPath;
    let evidence = &mut session.signed.evaluator_evidence;
    evidence.payload_digest = Digest32::of_bytes(&session.signed.binding.signing_bytes().unwrap());
    evidence.signature = SigningKey::from_bytes(&[83; 32])
        .sign(&evidence.signing_bytes())
        .to_bytes();
    let candidate = session.signed.binding.selected_candidate.clone();
    let error = session.evaluate(&input, &candidate, 1000).unwrap_err();
    assert!(error.to_string().contains("low-confidence slow path"));
}
