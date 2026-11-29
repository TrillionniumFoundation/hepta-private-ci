//! Opt-in local qualification publication. None of these types grants effect authority.

use super::*;

/// Host-owned stable identities. Changing either value is a distinct operation;
/// these digests do not authenticate a namespace or provide global deduplication.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductQualificationOperationV1 {
    pub publication_namespace: Digest32,
    pub operation_id: Digest32,
}

/// The host declares its trusted clock's unit/profile before publication.
/// Counts and bytes bound the stored capsule, not total process memory.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductQualificationPublicationPolicyV1 {
    pub clock_profile: Digest32,
    pub max_record_bytes: usize,
    pub retention_receipt_digests: usize,
    pub snapshot_ids: usize,
}

impl ProductQualificationPublicationPolicyV1 {
    pub(super) fn codec(self) -> Result<QualificationCodecLimitsV1, ProductInputRetentionErrorV1> {
        if self.clock_profile.is_zero()
            || !(1..=1024 * 1024).contains(&self.max_record_bytes)
            || self.retention_receipt_digests > 4096
            || self.snapshot_ids > 4096
        {
            return Err(ProductInputRetentionErrorV1::InvalidPolicy);
        }
        Ok(QualificationCodecLimitsV1 {
            max_bytes: self.max_record_bytes,
            retention_digests: self.retention_receipt_digests,
            snapshot_ids: self.snapshot_ids,
        })
    }
}

/// Borrowed arguments for an actual original-owner E3 read. A caller-supplied
/// source digest or temporal receipt cannot replace this retained owner.
pub struct ProductQualificationSourceV1<'a, A> {
    pub product_plan: &'a ProductFrozenEvaluationPlanV1,
    pub candidate_plan: &'a TemporalEvaluationPlan,
    pub baseline_plan: &'a TemporalEvaluationPlan,
    pub retained_evaluation: &'a mut RetainedProductEvaluationV2<A>,
}

/// The verifier and time come from current host authority. The request is not
/// itself permission to publish or a substitute for signature verification.
pub struct ProductQualificationPublicationRequestV1<'a> {
    pub context: &'a ProductQualificationContextV1,
    pub evidence: &'a SignedEvaluationEvidenceV1,
    pub timing: ProductTimingEvidenceV1<'a>,
    pub verifier: &'a LearningEvidenceVerifierV1,
    /// Trusted host time in the publication owner's declared clock profile.
    pub now: u64,
}

/// Current duration policy must be supplied explicitly; historical policy is
/// never silently substituted when the published evidence is used again.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductQualificationCurrentTimingV1 {
    Qualification,
    SystemLongitudinal { minimum_window_micros: u64 },
}

pub struct ProductQualificationCurrentUseV1<'a> {
    pub verifier: &'a LearningEvidenceVerifierV1,
    pub now: u64,
    pub clock_profile: Digest32,
    pub timing: ProductQualificationCurrentTimingV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductQualificationDeliveryV1 {
    NewPublication,
    HistoricalReadback,
}

/// A whole previously sealed receipt, exposed only after actual authority ACK.
/// Historical delivery is neither a new publication nor current-use approval.
#[derive(Clone, Debug)]
pub struct RetainedProductQualificationReceiptV1 {
    pub(super) capsule: StoredQualificationCapsuleV1,
    pub(super) source_digest: Digest32,
    pub(super) delivery: ProductQualificationDeliveryV1,
    pub(super) anchor: ProductInputRetentionAnchorV1,
}

impl RetainedProductQualificationReceiptV1 {
    #[must_use]
    pub fn receipt(&self) -> &ProductQualificationReceiptV1 {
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
}

/// Concrete local evidence owner with the original independent host anchor
/// authority. Its single operation is separate from any legacy external sink.
/// The host retains namespace admission, source-use enforcement and deployment.
pub struct RetainedProductQualificationV1<A> {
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

impl<A: HoldoutAnchorAuthorityV1> RetainedProductQualificationV1<A> {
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

    pub(super) fn acknowledge_append(&mut self) -> Result<(), ProductInputRetentionErrorV1> {
        if self.is_indeterminate() {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        let local = self.journal.anchor();
        let next = HoldoutAnchorV1 {
            sequence: local
                .sequence
                .checked_add(1)
                .ok_or(ProductInputRetentionErrorV1::Capacity)?,
            head: local.head,
        };
        if Some(next.sequence) != self.acknowledged.sequence.checked_add(1) {
            self.poisoned = true;
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        match self
            .authority
            .compare_and_swap_anchor(self.job, self.acknowledged, next)
        {
            Ok(true) => {
                self.acknowledged = next;
                Ok(())
            }
            outcome => {
                self.poisoned = true;
                match outcome {
                    Err(error) => Err(ProductInputRetentionErrorV1::Authority(error)),
                    Ok(_) => Err(ProductInputRetentionErrorV1::Indeterminate),
                }
            }
        }
    }
}
