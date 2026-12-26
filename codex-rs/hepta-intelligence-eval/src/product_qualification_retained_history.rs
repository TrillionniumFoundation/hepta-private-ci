//! Original pre-cohort journals, read through the current physical holdout owner.
//! These types cannot be supplied to current evaluation, publication, signed
//! execution, or cohort APIs. Reading history never renews its trust or time.

use super::*;
use crate::FinalHoldoutCasStoreV1;
use crate::HoldoutAnchorAuthorityV1;
use crate::HoldoutAnchorV1;
use crate::IndependentEvaluationDispositionV1;
use crate::ProductEvaluationInputOriginV1;
use crate::ProductEvaluationResultDeliveryV2;
use crate::ProductEvaluationRetentionPolicyV2;
use crate::ProductInputRetentionAnchorV1;
use crate::ProductInputRetentionErrorV1;
use crate::ProductInputRetentionLimitsV1;
use crate::ProductInputRetentionPolicyV1;
use crate::ProductInputRetentionStorageV1;
use crate::ProductMetricSourceV1;
use crate::ProductQualificationDeliveryV1;
use crate::ProductQualificationOperationV1;
use crate::ProductQualificationPublicationPolicyV1;
use crate::ProductTimingEvidenceV1;

use HistoricalProductQualificationReceiptV1 as ProductQualificationReceiptV1;
use HistoricalProductTemporalReceiptV1 as ProductTemporalEvaluationReceiptV1;
use super::LegacyProductEvaluationPlanV1 as ProductFrozenEvaluationPlanV1;

#[path = "product_retained_history_numeric.rs"]
mod numeric;
pub use numeric::HistoricalProductNumericProfileV1;
#[path = "product_retained_history_bindings.rs"]
mod bindings;
#[path = "product_retained_history_inputs.rs"]
mod inputs;
pub use inputs::HistoricalProductEvaluationInputsV1;
#[path = "product_retained_history_results.rs"]
mod results;
pub use results::HistoricalProductEvaluationV2;
pub use results::HistoricalProductTemporalEvaluationV2;
#[path = "product_retained_history_result_codec.rs"]
mod result_codec;
#[path = "product_retained_history_qualification.rs"]
mod qualification;
pub use qualification::HistoricalProductQualificationSourceV1;
pub use qualification::HistoricalProductQualificationV1;
pub use qualification::HistoricalRetainedProductQualificationV1;
#[path = "product_retained_history_qualification_codec.rs"]
mod qualification_codec;

/// Exact original plans and an explicit original numeric profile. There is no
/// automatic profile probing and no conversion into a current frozen plan.
#[doc = include_str!("product_retained_history_api_boundaries.md")]
#[derive(Clone, Copy)]
pub struct HistoricalProductEvaluationRequestV1<'a> {
    pub product_plan: &'a LegacyProductEvaluationPlanV1,
    pub candidate_plan: &'a TemporalEvaluationPlan,
    pub baseline_plan: &'a TemporalEvaluationPlan,
    pub numeric_profile: HistoricalProductNumericProfileV1,
}

/// Complete historical fields. Its private seal is retained, not reissued.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HistoricalProductTemporalReceiptV1 {
    pub holdout: FinalHoldoutJournalReceiptV1,
    pub product_plan: LegacyProductEvaluationPlanV1,
    pub candidate: TemporalEvaluationReceipt,
    pub baseline: TemporalEvaluationReceipt,
    pub metrics: Vec<MetricGateV1>,
    pub estimate_receipt_digest: Digest32,
    pub support_audit_digest: Digest32,
    pub confidence_receipt_digest: Digest32,
    pub snapshot_ids: Vec<StableId>,
    pub future_window_ids: Vec<StableId>,
    pub execution_digest: Digest32,
    pub authority: AuthorityPosture,
    receipt_seal: Digest32,
}

impl HistoricalProductTemporalReceiptV1 {
    pub fn validate_integrity(&self) -> Result<(), ProductEvaluationError> {
        self.product_plan.validate_integrity()?;
        self.candidate.validate_integrity()?;
        self.baseline.validate_integrity()?;
        let expected_metrics = derive_metric_gates(
            &self.product_plan,
            &self.candidate.estimate,
            &self.baseline.estimate,
        )?;
        if expected_metrics != self.metrics {
            return Err(ProductEvaluationError::Integrity("metric evidence"));
        }
        let (estimate, support, confidence) =
            comparison_digests(&self.candidate, &self.baseline, &self.metrics);
        if self.estimate_receipt_digest != estimate
            || self.support_audit_digest != support
            || self.confidence_receipt_digest != confidence
        {
            return Err(ProductEvaluationError::Integrity("comparison evidence"));
        }
        let expected_execution = execution_digest(
            &self.holdout,
            &self.product_plan,
            &self.candidate,
            &self.baseline,
            &self.metrics,
            &self.snapshot_ids,
            &self.future_window_ids,
            estimate,
            support,
            confidence,
        );
        if self.execution_digest != expected_execution {
            return Err(ProductEvaluationError::Integrity("product evaluation"));
        }
        self.numeric_profile()?;
        Ok(())
    }
}

/// Original qualification fields; this is not a current qualification receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HistoricalProductQualificationReceiptV1 {
    pub temporal_execution_digest: Digest32,
    pub candidate_id: StableId,
    pub evaluator: AuthenticatedPrincipalV1,
    pub generator: AuthenticatedPrincipalV1,
    pub objective_digest: Digest32,
    pub dataset_digest: Digest32,
    pub snapshot_ids: Vec<StableId>,
    pub claim_scope: EvaluationClaimScopeV1,
    pub decision: SignedEvaluationDecisionV1,
    pub publication_digest: Digest32,
    pub evidence_digest: Digest32,
    pub authority: AuthorityPosture,
    receipt_seal: Digest32,
}

impl HistoricalProductQualificationReceiptV1 {
    pub fn validate_integrity(&self) -> Result<(), ProductEvaluationError> {
        if self.temporal_execution_digest.is_zero()
            || self.objective_digest.is_zero()
            || self.dataset_digest.is_zero()
            || self.publication_digest.is_zero()
            || self.decision.decision.evidence_digest.is_zero()
            || self.decision.trust_digest.is_zero()
            || self.decision.authentication_digest.is_zero()
            || self.snapshot_ids.is_empty()
            || self.authority.grants_any()
            || self.decision.decision.authority.grants_any()
            || self.decision.decision.candidate_id != self.candidate_id
        {
            return Err(ProductEvaluationError::Integrity("qualification receipt"));
        }
        let expected = product_qualification_evidence_digest(self);
        if self.evidence_digest != expected {
            return Err(ProductEvaluationError::Integrity(
                "qualification receipt seal",
            ));
        }
        self.numeric_profile()?;
        Ok(())
    }
}

fn product_qualification_evidence_digest(receipt: &ProductQualificationReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.intelligence-eval.product-qualification.v4".to_vec();
    for digest in [
        receipt.temporal_execution_digest,
        receipt.objective_digest,
        receipt.dataset_digest,
        receipt.decision.decision.evidence_digest,
        receipt.decision.trust_digest,
        receipt.decision.authentication_digest,
        receipt.publication_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    // The evaluator evidence digest is opaque here. Bind the complete public
    // decision as well, so changing its disposition or lineage cannot preserve
    // a terminal receipt that downstream consumers treat as qualified.
    let decision = &receipt.decision.decision;
    for id in [
        &decision.evaluation_id,
        &decision.candidate_id,
        &decision.baseline_id,
    ] {
        push_id(&mut bytes, id);
    }
    bytes.push(match decision.disposition {
        IndependentEvaluationDispositionV1::EligibleForIndependentSelection => 0,
        IndependentEvaluationDispositionV1::Ineligible => 1,
        IndependentEvaluationDispositionV1::InsufficientEvidence => 2,
    });
    push_ids(&mut bytes, &decision.failed_metrics);
    push_id(&mut bytes, &receipt.candidate_id);
    push_principal(&mut bytes, &receipt.evaluator);
    push_principal(&mut bytes, &receipt.generator);
    bytes.push(match receipt.claim_scope {
        EvaluationClaimScopeV1::Qualification => 0,
        EvaluationClaimScopeV1::SystemLongitudinal => 1,
    });
    push_ids(&mut bytes, &receipt.snapshot_ids);
    bytes.push(u8::from(receipt.authority.grants_any()));
    bytes.push(u8::from(receipt.decision.decision.authority.grants_any()));
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "product_retained_history_test_support.rs"]
pub(crate) mod test_support;
