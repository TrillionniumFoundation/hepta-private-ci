//! Original qualification fields held separately from current qualification.

use super::*;

pub struct HistoricalProductQualificationSourceV1<'a, A> {
    pub product_plan: &'a LegacyProductEvaluationPlanV1,
    pub candidate_plan: &'a TemporalEvaluationPlan,
    pub baseline_plan: &'a TemporalEvaluationPlan,
    pub retained_evaluation: &'a mut HistoricalProductEvaluationV2<A>,
    pub numeric_profile: HistoricalProductNumericProfileV1,
}

#[derive(Clone, Debug)]
pub struct HistoricalRetainedProductQualificationV1 {
    pub(super) original_bytes: Vec<u8>,
    pub(super) capsule: StoredQualificationCapsuleV1,
    pub(super) source_digest: Digest32,
    pub(super) delivery: ProductQualificationDeliveryV1,
    pub(super) anchor: ProductInputRetentionAnchorV1,
}

impl HistoricalRetainedProductQualificationV1 {
    #[must_use]
    pub fn receipt(&self) -> &HistoricalProductQualificationReceiptV1 {
        &self.capsule.receipt
    }
    #[must_use]
    pub fn context(&self) -> &ProductQualificationContextV1 {
        &self.capsule.request.context
    }
    #[must_use]
    pub fn evidence(&self) -> &SignedEvaluationEvidenceV1 {
        &self.capsule.request.evidence
    }
    /// Original observed time only; never the current verification clock.
    #[must_use]
    pub fn qualified_at(&self) -> u64 {
        self.capsule.request.qualified_at
    }
    /// Original timing and duration policy, retained as historical evidence.
    #[must_use]
    pub fn historical_timing(&self) -> ProductTimingEvidenceV1<'_> {
        stored_timing(&self.capsule.request.timing)
    }
    #[must_use]
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    #[must_use]
    pub fn delivery(&self) -> ProductQualificationDeliveryV1 {
        self.delivery
    }
    #[must_use]
    pub fn anchor(&self) -> ProductInputRetentionAnchorV1 {
        self.anchor
    }

    /// Exact acknowledged historical capsule, without any current approval.
    #[must_use]
    pub fn original_bytes(&self) -> &[u8] {
        &self.original_bytes
    }
}

pub struct HistoricalProductQualificationV1<A> {
    pub(super) journal: FileQualificationPublicationJournalV1,
    pub(super) job: Digest32,
    pub(super) contract: Digest32,
    pub(super) source_digest: Digest32,
    pub(super) operation: ProductQualificationOperationV1,
    pub(super) policy: ProductQualificationPublicationPolicyV1,
    pub(super) authority: A,
    pub(super) acknowledged: HoldoutAnchorV1,
    pub(super) poisoned: bool,
}

impl<A: HoldoutAnchorAuthorityV1> HistoricalProductQualificationV1<A> {
    /// Local diagnostics may contain an unacknowledged tail; not a receipt.
    #[must_use]
    pub fn anchor(&self) -> ProductInputRetentionAnchorV1 {
        let anchor = self.journal.anchor();
        ProductInputRetentionAnchorV1 {
            sequence: anchor.sequence,
            head: anchor.head,
        }
    }
    #[must_use]
    pub fn is_indeterminate(&self) -> bool {
        self.poisoned || self.journal.is_indeterminate()
    }

    pub(super) fn ensure_current(&mut self) -> Result<(), ProductInputRetentionErrorV1> {
        if self.is_indeterminate() {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        let current = self.authority.current_anchor(self.job).map_err(|error| {
            self.poisoned = true;
            ProductInputRetentionErrorV1::Authority(error)
        })?;
        let local = self.journal.anchor();
        if current != self.acknowledged
            || Some(current.sequence) != local.sequence.checked_add(1)
            || current.head != local.head
        {
            self.poisoned = true;
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        Ok(())
    }


}
