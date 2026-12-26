//! Same-execution consumption of sealed product qualification evidence.
//!
//! This is an in-process integrity boundary. The host still owns publication
//! durability, current trust distribution, frozen-plan persistence and source
//! data provenance. A successful consumption grants no execution authority.

use super::*;

/// A qualification rechecked against its actual estimator execution and the
/// host's current verifier. Only the consuming function constructs this view.
#[derive(Debug)]
pub struct ConsumedProductQualificationV1<'a> {
    qualification: &'a ProductQualificationReceiptV1,
    consumption_digest: Digest32,
}

impl ConsumedProductQualificationV1<'_> {
    #[must_use]
    pub fn qualification(&self) -> &ProductQualificationReceiptV1 {
        self.qualification
    }

    #[must_use]
    pub fn consumption_digest(&self) -> Digest32 {
        self.consumption_digest
    }
}

/// Consume a Qualification-scope product receipt with its exact sealed temporal
/// comparison. Reconstruct the signed bundle from that comparison, then verify
/// both original signers at the actual use time. SystemLongitudinal needs its
/// separate timing evidence and is intentionally outside this V1 contract.
pub fn consume_product_qualification_v1<'a>(
    temporal: &ProductTemporalEvaluationReceiptV1,
    qualification: &'a ProductQualificationReceiptV1,
    bundle: &IndependentEvaluationBundleV1,
    roles: &[MetricRoleContractV2],
    evidence: &SignedEvaluationEvidenceV1,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<ConsumedProductQualificationV1<'a>, ProductEvaluationError> {
    qualification.validate_integrity()?;
    let expected = product_qualification_bundle(
        temporal,
        &ProductQualificationContextV1 {
            generator: bundle.generator.clone(),
            evaluator: bundle.evaluator.clone(),
            retention_receipt_digests: bundle.retention_receipt_digests.clone(),
            unlearning_receipt_digest: bundle.unlearning_receipt_digest,
        },
    )?;
    if temporal.authority.grants_any()
        || bundle != &expected
        || roles != temporal.product_plan.metric_roles.as_slice()
        || qualification.temporal_execution_digest != temporal.execution_digest
        || qualification.candidate_id != expected.candidate_id
        || qualification.generator != expected.generator
        || qualification.evaluator != expected.evaluator
        || qualification.objective_digest != expected.objective_digest
        || qualification.dataset_digest != expected.dataset_digest
        || qualification.snapshot_ids != expected.snapshot_ids
        || qualification.claim_scope != EvaluationClaimScopeV1::Qualification
        || expected.claim_scope != EvaluationClaimScopeV1::Qualification
    {
        return Err(ProductEvaluationError::Binding(
            "product qualification consumption",
        ));
    }
    let current =
        decide_with_signed_evidence_v2(expected, roles.to_vec(), evidence, verifier, now)?;
    if current != qualification.decision {
        return Err(ProductEvaluationError::Binding("current product decision"));
    }
    let mut bytes = b"hepta.intelligence-eval.product-consumption.v1\0".to_vec();
    for digest in [
        temporal.execution_digest,
        qualification.evidence_digest,
        qualification.publication_digest,
        current.authentication_digest,
        current.trust_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(ConsumedProductQualificationV1 {
        qualification,
        consumption_digest: Digest32::of_bytes(&bytes),
    })
}

pub(super) fn product_qualification_bundle(
    temporal: &ProductTemporalEvaluationReceiptV1,
    context: &ProductQualificationContextV1,
) -> Result<IndependentEvaluationBundleV1, ProductEvaluationError> {
    if temporal
        .execution_evaluator
        .as_ref()
        .is_some_and(|evaluator| evaluator != &context.evaluator)
    {
        return Err(ProductEvaluationError::Binding("execution evaluator"));
    }
    temporal.validate_integrity()?;
    let frozen = &temporal.product_plan.frozen_plan;
    Ok(IndependentEvaluationBundleV1 {
        evaluation_id: frozen.plan_id.clone(),
        candidate_id: frozen.candidate_id.clone(),
        baseline_id: frozen.baseline_id.clone(),
        claim_scope: frozen.claim_scope,
        generator: context.generator.clone(),
        evaluator: context.evaluator.clone(),
        frozen_plan: frozen.clone(),
        holdout_use: temporal.holdout.use_receipt.clone(),
        objective_digest: frozen.objective_digest,
        dataset_digest: frozen.dataset_digest,
        estimand_digest: frozen.estimand_digest,
        estimate_receipt_digest: temporal.estimate_receipt_digest,
        support_audit_digest: temporal.support_audit_digest,
        confidence_receipt_digest: temporal.confidence_receipt_digest,
        retention_receipt_digests: context.retention_receipt_digests.clone(),
        unlearning_receipt_digest: context.unlearning_receipt_digest,
        snapshot_ids: temporal.snapshot_ids.clone(),
        future_window_ids: temporal.future_window_ids.clone(),
        family_alpha_ppm: frozen.family_alpha_ppm,
        simultaneous_comparisons: frozen.simultaneous_comparisons,
        metrics: temporal.metrics.clone(),
    })
}
