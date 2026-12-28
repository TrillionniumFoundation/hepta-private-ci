//! Synthetic signed plans exercise the current two-stage admission contract.
use super::*;

fn signer(
    name: &str,
    controller: &str,
    seed: u8,
    role: LearningEvidenceRoleV1,
) -> codex_hepta_learning_ledger::TrustedLearningSignerV1 {
    let key = ed25519_dalek::SigningKey::from_bytes(&[seed; 32])
        .verifying_key()
        .to_bytes();
    codex_hepta_learning_ledger::TrustedLearningSignerV1 {
        principal: codex_hepta_learning_ledger::AuthenticatedPrincipalV1 {
            principal_id: i(name),
            credential_chain_digest: d(name.as_bytes()),
            signing_key_digest: d(&key),
            scope_digest: d(b"scope"),
            authority_epoch: 7,
            authenticated_at: 10,
            expires_at: 100,
        },
        controller_id: i(controller),
        verifying_key: key,
        roles: vec![role],
        revoked_at: None,
    }
}

fn verifier() -> LearningEvidenceVerifierV1 {
    LearningEvidenceVerifierV1::new(codex_hepta_learning_ledger::LearningEvidenceTrustV1 {
        scope_digest: d(b"scope"),
        objective_digest: d(b"objective"),
        authority_epoch: 7,
        signers: vec![
            signer(
                "generator",
                "generator-controller",
                1,
                LearningEvidenceRoleV1::Generator,
            ),
            signer(
                "evaluator",
                "evaluator-controller",
                2,
                LearningEvidenceRoleV1::Evaluator,
            ),
        ],
    })
    .unwrap()
}

fn signed(
    verifier: &LearningEvidenceVerifierV1,
    principal: &str,
    seed: u8,
    role: LearningEvidenceRoleV1,
    issued_at: u64,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    use ed25519_dalek::Signer;
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: i(principal),
        principal_id: i(principal),
        role,
        trust_digest: verifier.trust_digest(),
        scope_digest: d(b"scope"),
        objective_digest: d(b"objective"),
        authority_epoch: 7,
        issued_at,
        expires_at: 90,
        payload_digest: d(payload),
        signature: [0; 64],
    };
    evidence.signature = ed25519_dalek::SigningKey::from_bytes(&[seed; 32])
        .sign(&evidence.signing_bytes())
        .to_bytes();
    evidence
}

#[test]
fn canonical_digest_and_generator_signature_bind_every_design_field() {
    let mut original = plan();
    original.frozen_at_unix_ms = 20_000;
    original.future_start_unix_ms = 30_000;
    original.future_end_unix_ms = 40_000;
    original.frozen_plan_digest = structural_comparison_plan_digest_v1(&original).unwrap();
    let observed = result();
    let verifier = verifier();
    let generator_plan = signed(
        &verifier,
        "generator",
        1,
        LearningEvidenceRoleV1::Generator,
        20,
        &structural_comparison_plan_signing_payload_v1(&original).unwrap(),
    );
    let evidence = SignedStructuralComparisonV1 {
        generator_plan: generator_plan.clone(),
        evaluator_observation: signed(
            &verifier,
            "evaluator",
            2,
            LearningEvidenceRoleV1::Evaluator,
            40,
            &structural_comparison_signing_payload_v1(&original, &observed).unwrap(),
        ),
    };
    assert_eq!(
        assess_signed_structural_comparison_v1(&original, &observed, &evidence, &verifier, 50)
            .unwrap()
            .disposition,
        StructuralComparisonDispositionV1::EligibleForIndependentStatisticalReview,
    );
    let mut variants = Vec::new();
    macro_rules! changed {
        ($field:ident, $value:expr) => {{
            let mut changed = original.clone();
            changed.$field = $value;
            variants.push((stringify!($field), changed));
        }};
    }
    changed!(candidate_id, i("candidate:changed"));
    changed!(predecessor_id, i("predecessor:changed"));
    changed!(no_change_id, i("no-change:changed"));
    changed!(mutation, StructuralMutationKindV1::Merge);
    changed!(topology_admission_digest, d(b"changed-admission"));
    changed!(objective_digest, d(b"changed-objective"));
    changed!(rollback_plan_digest, d(b"changed-rollback"));
    changed!(generation, 2);
    changed!(dataset_digest, d(b"changed-dataset"));
    changed!(metric_policy_digest, d(b"changed-policy"));
    changed!(frozen_at_unix_ms, 19_000);
    changed!(future_start_unix_ms, 29_000);
    changed!(future_end_unix_ms, 41_000);
    changed!(maximum_compute_increase_ppm, 1);
    changed!(maximum_latency_increase_ppm, 1);
    changed!(maximum_rss_increase_ppm, 1);
    changed!(maximum_negative_transfer_ppm, 1);
    changed!(maximum_retention_loss_ppm, 1);
    changed!(minimum_ablation_delta_q24, 2);
    assert_eq!(variants.len(), 19);
    for (field, changed) in variants {
        assert_ne!(
            structural_comparison_plan_digest_v1(&changed).unwrap(),
            original.frozen_plan_digest,
            "{field}"
        );
        assert!(
            verifier
                .verify(
                    LearningEvidenceRoleV1::Generator,
                    &generator_plan,
                    &structural_comparison_plan_signing_payload_v1(&changed).unwrap(),
                    50,
                )
                .is_err(),
            "{field}"
        );
        let changed_evidence = SignedStructuralComparisonV1 {
            generator_plan: generator_plan.clone(),
            evaluator_observation: signed(
                &verifier,
                "evaluator",
                2,
                LearningEvidenceRoleV1::Evaluator,
                40,
                &structural_comparison_signing_payload_v1(&changed, &observed).unwrap(),
            ),
        };
        let decision = assess_signed_structural_comparison_v1(
            &changed,
            &observed,
            &changed_evidence,
            &verifier,
            50,
        );
        if matches!(
            field,
            "objective_digest" | "frozen_at_unix_ms" | "future_end_unix_ms"
        ) {
            assert_eq!(
                decision,
                Err(StructuralComparisonErrorV1::InvalidObservation),
                "{field}"
            );
        } else {
            assert!(
                matches!(
                    decision,
                    Err(StructuralComparisonErrorV1::Authentication(_))
                ),
                "{field}"
            );
        }
    }
    let mut changed_reference = original.clone();
    changed_reference.frozen_plan_digest = d(b"another-external-plan-reference");
    assert_eq!(
        structural_comparison_plan_digest_v1(&changed_reference).unwrap(),
        original.frozen_plan_digest
    );
    assert!(
        verifier
            .verify(
                LearningEvidenceRoleV1::Generator,
                &generator_plan,
                &structural_comparison_plan_signing_payload_v1(&changed_reference).unwrap(),
                50,
            )
            .is_err()
    );
}
