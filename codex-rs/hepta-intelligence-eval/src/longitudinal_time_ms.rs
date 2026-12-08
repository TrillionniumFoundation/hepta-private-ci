//! Longitudinal admission for original Unix-millisecond credentials/signatures.
//! Observed collection intervals stay in microseconds. Only derived receipts
//! bridge these domains; the original verifier and principal clocks stay in ms.

use crate::IndependentEvaluationBundleV1;
use crate::LongitudinalTimeEvidenceV1;
use crate::MetricRoleContractV2;
use crate::SignedEvaluationDecisionV1;
use crate::SignedEvaluationError;
use crate::SignedEvaluationEvidenceV1;
use crate::UnixMillisecondsV1;
use crate::UnixTimeReceiptErrorV1;
use crate::VerifiedUnixMillisecondTimeReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::verify_signed_actor_separation;
use codex_hepta_learning_ledger::verify_signed_role_separation;
use codex_hepta_types::Digest32;

pub fn longitudinal_evaluation_signing_payload_v4_unix_millis(
    bundle: &IndependentEvaluationBundleV1,
    roles: &[MetricRoleContractV2],
    timing: &LongitudinalTimeEvidenceV1,
    minimum_window_micros: u64,
) -> Result<Vec<u8>, SignedEvaluationError> {
    let mut bytes = b"hepta.intelligence-eval.signed-request.v4.original-ms-derived-us\0".to_vec();
    bytes.extend_from_slice(&crate::longitudinal_evaluation_signing_payload_v3(
        bundle,
        roles,
        timing,
        minimum_window_micros,
    )?);
    Ok(bytes)
}

pub(crate) fn decide_with_signed_longitudinal_evidence_v4_unix_millis(
    bundle: IndependentEvaluationBundleV1,
    roles: Vec<MetricRoleContractV2>,
    evidence: &SignedEvaluationEvidenceV1,
    timing: &LongitudinalTimeEvidenceV1,
    minimum_window_micros: u64,
    verifier: &LearningEvidenceVerifierV1,
    now: UnixMillisecondsV1,
) -> Result<SignedEvaluationDecisionV1, SignedEvaluationError> {
    let payload = longitudinal_evaluation_signing_payload_v4_unix_millis(
        &bundle,
        &roles,
        timing,
        minimum_window_micros,
    )?;
    let authentication =
        crate::signed_evaluation::authenticate(&bundle, evidence, verifier, &payload, now.0)?;
    let generator = VerifiedUnixMillisecondTimeReceiptV1::verify_original(
        LearningEvidenceRoleV1::Generator,
        &evidence.generator_plan,
        bundle.frozen_plan.plan_digest.as_array(),
        verifier,
        now,
    )?;
    let evaluator = VerifiedUnixMillisecondTimeReceiptV1::verify_original(
        LearningEvidenceRoleV1::Evaluator,
        &evidence.evaluator_bundle,
        &payload,
        verifier,
        now,
    )?;
    let observer_payload =
        crate::future_window_signing_payload_v1(&bundle, timing, minimum_window_micros)?;
    let observer = VerifiedUnixMillisecondTimeReceiptV1::verify_original(
        LearningEvidenceRoleV1::Observer,
        &timing.observer,
        &observer_payload,
        verifier,
        now,
    )?;
    verify_signed_role_separation(
        generator.original_verified(),
        observer.original_verified(),
        now.0,
    )?;
    verify_signed_actor_separation(
        evaluator.original_verified(),
        observer.original_verified(),
        now.0,
    )?;
    crate::longitudinal_time::validate_observed_windows_with_times(
        &bundle,
        timing,
        generator.issued_at().0,
        observer.issued_at().0,
        minimum_window_micros,
        now.checked_microseconds()?.0,
    )?;
    let mut bytes = b"hepta.intelligence-eval.ms-signature-us-time-admission.v1".to_vec();
    for digest in [
        authentication,
        generator.digest(),
        evaluator.digest(),
        observer.digest(),
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(SignedEvaluationDecisionV1 {
        // Authenticated principals retain their original millisecond validity.
        decision: crate::decide_independently_v2(bundle, roles, now.0)?,
        trust_digest: verifier.trust_digest(),
        authentication_digest: Digest32::of_bytes(&bytes),
    })
}

impl From<UnixTimeReceiptErrorV1> for SignedEvaluationError {
    fn from(error: UnixTimeReceiptErrorV1) -> Self {
        match error {
            UnixTimeReceiptErrorV1::Evidence(error) => Self::Evidence(error),
            UnixTimeReceiptErrorV1::Overflow => Self::Timing("unix_ms_to_us_overflow"),
        }
    }
}
