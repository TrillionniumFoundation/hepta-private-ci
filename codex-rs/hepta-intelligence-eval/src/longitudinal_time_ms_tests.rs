//! Virtual-clock cryptographic admission; no observed future-calendar result.
use super::*;
use pretty_assertions::assert_eq;

#[path = "self_evolution_selection_millis_tests.rs"]
mod selection;

fn millisecond_fixture() -> Fixture {
    let mut f = Fixture::new();
    f.timing.frozen_unix_micros *= 1000;
    for window in &mut f.timing.windows {
        window.starts_unix_micros *= 1000;
        window.ends_unix_micros *= 1000;
    }
    f
}
fn attest(f: &mut Fixture) -> SignedEvaluationEvidenceV1 {
    let observed = must(
        future_window_signing_payload_v1(&f.bundle, &f.timing, 10_000),
        "observer microseconds",
    );
    f.timing.observer = f.sign(2, LearningEvidenceRoleV1::Observer, &observed, 45);
    let evaluated = must(
        crate::longitudinal_time_ms::longitudinal_evaluation_signing_payload_v4_unix_millis(
            &f.bundle, &f.roles, &f.timing, 10_000,
        ),
        "distinct v4 evaluator payload",
    );
    SignedEvaluationEvidenceV1 {
        generator_plan: f.sign(
            0,
            LearningEvidenceRoleV1::Generator,
            f.bundle.frozen_plan.plan_digest.as_array(),
            10,
        ),
        evaluator_bundle: f.sign(1, LearningEvidenceRoleV1::Evaluator, &evaluated, 50),
    }
}
fn decide(
    f: &Fixture,
    evidence: &SignedEvaluationEvidenceV1,
) -> Result<SignedEvaluationDecisionV1, SignedEvaluationError> {
    crate::longitudinal_time_ms::decide_with_signed_longitudinal_evidence_v4_unix_millis(
        f.bundle.clone(),
        f.roles.clone(),
        evidence,
        &f.timing,
        10_000,
        &f.verifier,
        UnixMillisecondsV1(50),
    )
}

#[test]
fn original_ms_credentials_join_observed_us_windows_without_rewriting_signed_bytes() {
    let mut f = millisecond_fixture();
    let evidence = attest(&mut f);
    let original = (
        evidence.generator_plan.clone(),
        evidence.evaluator_bundle.clone(),
        f.timing.observer.clone(),
    );
    let result = must(decide(&f, &evidence), "authenticated ms to us admission");
    assert_eq!(
        result.decision.disposition,
        IndependentEvaluationDispositionV1::EligibleForIndependentSelection
    );
    assert_eq!(
        result.decision.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(
        (
            evidence.generator_plan.clone(),
            evidence.evaluator_bundle.clone(),
            f.timing.observer.clone()
        ),
        original
    );
    let v3 = must(
        longitudinal_evaluation_signing_payload_v3(&f.bundle, &f.roles, &f.timing, 10_000),
        "v3",
    );
    assert_ne!(
        Digest32::of_bytes(&v3),
        evidence.evaluator_bundle.payload_digest
    );
    assert!(
        decide_with_signed_longitudinal_evidence_v3(
            f.bundle.clone(),
            f.roles.clone(),
            &evidence,
            &f.timing,
            10_000,
            &f.verifier,
            50
        )
        .is_err()
    );
    f.bundle.retention_receipt_digests.clear();
    let evidence = attest(&mut f);
    assert_eq!(
        must(decide(&f, &evidence), "formal retention gate")
            .decision
            .disposition,
        IndependentEvaluationDispositionV1::InsufficientEvidence
    );
}

#[test]
fn valid_original_signatures_do_not_authorize_unobserved_or_rebound_intervals() {
    for mutation in 0..3 {
        let mut f = millisecond_fixture();
        match mutation {
            0 => f.timing.windows[1].ends_unix_micros = 46_000,
            1 => f.timing.frozen_unix_micros = 9_000,
            2 => f.timing.windows[1].observed_source_cut = f.timing.windows[0].observed_source_cut,
            _ => unreachable!(),
        }
        let evidence = attest(&mut f);
        assert!(matches!(
            decide(&f, &evidence),
            Err(SignedEvaluationError::Timing(_))
        ));
    }
}

#[test]
fn old_signature_cannot_be_reused_after_scaling_the_original_issued_field() {
    let mut f = millisecond_fixture();
    let mut evidence = attest(&mut f);
    evidence.generator_plan.issued_at *= 1000;
    assert!(decide(&f, &evidence).is_err());
    let mut evidence = attest(&mut f);
    evidence.evaluator_bundle.signature[0] ^= 1;
    assert!(decide(&f, &evidence).is_err());
}
