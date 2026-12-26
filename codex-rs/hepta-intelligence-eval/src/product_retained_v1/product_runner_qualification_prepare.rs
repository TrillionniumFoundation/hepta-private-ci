//! Original signed qualification preparation and private receipt sealing.
//! Publication owners must commit before exposing the complete sealed receipt.

use super::*;

/// Constructed only by the original signed decision path in this module.
/// This private value does not acknowledge a publication.
pub(super) struct PreparedProductQualificationV1 {
    temporal_execution_digest: Digest32,
    candidate_id: StableId,
    evaluator: AuthenticatedPrincipalV1,
    generator: AuthenticatedPrincipalV1,
    objective_digest: Digest32,
    dataset_digest: Digest32,
    snapshot_ids: Vec<StableId>,
    claim_scope: EvaluationClaimScopeV1,
    pub(super) decision: SignedEvaluationDecisionV1,
}

pub(super) fn prepare_verified_qualification<S: FinalHoldoutCasStoreV1>(
    runner: &ProductEvaluationRunnerV1<S>,
    temporal: &ProductTemporalEvaluationReceiptV1,
    context: &ProductQualificationContextV1,
    evidence: &SignedEvaluationEvidenceV1,
    timing: ProductTimingEvidenceV1<'_>,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<PreparedProductQualificationV1, ProductEvaluationError> {
    let bundle = runner.qualification_bundle(temporal, context)?;
    let candidate_id = bundle.candidate_id.clone();
    let evaluator = bundle.evaluator.clone();
    let generator = bundle.generator.clone();
    let objective_digest = bundle.objective_digest;
    let dataset_digest = bundle.dataset_digest;
    let snapshot_ids = bundle.snapshot_ids.clone();
    let claim_scope = bundle.claim_scope;
    let roles = temporal.product_plan.metric_roles.clone();
    let decision = match timing {
        ProductTimingEvidenceV1::Qualification => {
            if bundle.claim_scope != EvaluationClaimScopeV1::Qualification {
                return Err(ProductEvaluationError::Binding("qualification scope"));
            }
            decide_with_signed_evidence_v2(bundle, roles, evidence, verifier, now)?
        }
        ProductTimingEvidenceV1::SystemLongitudinal {
            timing,
            minimum_window_micros,
        } => {
            if bundle.claim_scope != EvaluationClaimScopeV1::SystemLongitudinal {
                return Err(ProductEvaluationError::Binding("longitudinal scope"));
            }
            decide_with_signed_longitudinal_evidence_v3(
                bundle,
                roles,
                evidence,
                timing,
                minimum_window_micros,
                verifier,
                now,
            )?
        }
    };
    Ok(PreparedProductQualificationV1 {
        temporal_execution_digest: temporal.execution_digest,
        candidate_id,
        evaluator,
        generator,
        objective_digest,
        dataset_digest,
        snapshot_ids,
        claim_scope,
        decision,
    })
}

pub(super) fn seal_prepared_qualification(
    prepared: PreparedProductQualificationV1,
    publication_digest: Digest32,
) -> Result<ProductQualificationReceiptV1, ProductEvaluationError> {
    if publication_digest.is_zero() {
        return Err(ProductEvaluationError::Integrity("publication digest"));
    }
    let PreparedProductQualificationV1 {
        temporal_execution_digest,
        candidate_id,
        evaluator,
        generator,
        objective_digest,
        dataset_digest,
        snapshot_ids,
        claim_scope,
        decision,
    } = prepared;
    let mut receipt = ProductQualificationReceiptV1 {
        temporal_execution_digest,
        candidate_id,
        evaluator,
        generator,
        objective_digest,
        dataset_digest,
        snapshot_ids,
        claim_scope,
        decision,
        publication_digest,
        evidence_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
        receipt_seal: Digest32::ZERO,
    };
    receipt.evidence_digest = product_qualification_evidence_digest(&receipt);
    receipt.receipt_seal = product_qualification_seal(&receipt);
    receipt.validate_integrity()?;
    Ok(receipt)
}
