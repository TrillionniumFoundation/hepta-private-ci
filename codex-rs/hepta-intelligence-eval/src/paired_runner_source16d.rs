//! Explicit original-owner paired release protocol from Source16d.
//! Shared signed data, independent-role validation and durable publication
//! remain unchanged. The default Current entry keeps its original callback.

use super::*;

/// All data-dependent evaluation starts AFTER consume_paired. This is the same
/// FencedFinalHoldoutOwnerV1 instance/binding used by the existing OPE runner.
/// The first profile accepts only previously observed engineering evidence.
#[allow(clippy::too_many_arguments)]
pub fn evaluate_original_paired_full_information_source16d_v1<S, P, E, F>(
    owner: &mut FencedFinalHoldoutOwnerV1<S>,
    plan: &FrozenPairedPlanV1,
    manifest: &PairedManifestV1,
    provider: &mut P,
    generator_plan: &SignedLearningEvidenceV1,
    verifier: &LearningEvidenceVerifierV1,
    evaluator_attest: F,
    sink: &mut E,
    now: u64,
) -> Result<PublishedPairedEvaluationV1, PairedEvaluationError>
where
    S: FinalHoldoutCasStoreV1,
    P: PairedFinalHoldoutProviderV1,
    E: PairedEvaluationEvidenceSinkV1,
    F: FnOnce(&PairedEvaluationReceiptV1) -> Result<SignedLearningEvidenceV1, SignedEvidenceError>,
{
    manifest
        .validate(plan)
        .map_err(PairedEvaluationError::Profile)?;
    let spec = plan.spec();
    if provider
        .identities()
        .map_err(PairedEvaluationError::Provider)?
        != (spec.holdout_digest, spec.outcome_bundle_digest)
        || generator_plan.objective_digest != spec.objective_digest
    {
        return Err(invalid("escrow or objective identity"));
    }
    let generator = verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            generator_plan,
            &paired_plan_signing_payload_v1(plan).map_err(PairedEvaluationError::Profile)?,
            now,
        )
        .map_err(PairedEvaluationError::Signed)?;

    // Existing CAS/journal commits first. Rejection, conflict or indeterminate
    // commits return before the provider is invoked; no parallel release path.
    let holdout = owner
        .consume_paired(plan)
        .map_err(PairedEvaluationError::Holdout)?;
    let (data, observer_outcomes) =
        holdout_release::release_original_frozen_paired_holdout(owner, plan, &holdout, provider)?;
    if &data.manifest != manifest {
        return Err(invalid("released manifest changed"));
    }
    let statistics = data.derive(plan).map_err(PairedEvaluationError::Profile)?;
    let observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &observer_outcomes,
            &paired_observation_signing_payload_v1(plan).map_err(PairedEvaluationError::Profile)?,
            now,
        )
        .map_err(PairedEvaluationError::Signed)?;
    verify_signed_independent_roles_v1(&generator, &observer, now)
        .map_err(PairedEvaluationError::Signed)?;
    let mut evaluation = PairedEvaluationReceiptV1 {
        holdout,
        statistics,
        outcome_bundle_digest: spec.outcome_bundle_digest,
        execution_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
        receipt_seal: Digest32::ZERO,
    };
    evaluation.execution_digest = Digest32::of_bytes(&receipt_body(&evaluation));
    evaluation.receipt_seal = seal(
        b"hepta.paired-full-information.evaluation-seal.v1",
        &[evaluation.execution_digest],
    );
    let evaluator_receipt = evaluator_attest(&evaluation).map_err(PairedEvaluationError::Signed)?;
    let evaluator = verifier
        .verify(
            LearningEvidenceRoleV1::Evaluator,
            &evaluator_receipt,
            &paired_evaluation_signing_payload_v1(&evaluation)?,
            now,
        )
        .map_err(PairedEvaluationError::Signed)?;
    for other in [&generator, &observer] {
        verify_signed_independent_roles_v1(other, &evaluator, now)
            .map_err(PairedEvaluationError::Signed)?;
    }
    let authentication_digest = authentication_digest(
        verifier,
        [generator_plan, &observer_outcomes, &evaluator_receipt],
    );
    let decision = SignedPairedEvaluationV1 {
        evaluation,
        generator_plan: generator_plan.clone(),
        observer_outcomes,
        evaluator_receipt,
        trust_digest: verifier.trust_digest(),
        authentication_digest,
    };
    decision.validate(verifier, now)?;
    let publication_digest = sink
        .persist_paired(&decision)
        .map_err(PairedEvaluationError::Publication)?;
    if publication_digest.is_zero() {
        return Err(invalid("noncommitted publication"));
    }
    let receipt_seal = publication_seal(&decision, publication_digest);
    Ok(PublishedPairedEvaluationV1 {
        decision,
        publication_digest,
        receipt_seal,
    })
}
