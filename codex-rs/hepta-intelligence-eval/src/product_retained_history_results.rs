//! Original pre-cohort result custody. No fresh computation or publication.

use super::*;
use crate::product_evaluation_journal_v2::FileProductEvaluationJournalV2;
use crate::product_evaluation_journal_v2::StoredInputOriginV2;
use crate::product_input_journal::ProductInputJournalStatusV1;

/// The first original result, including its original attempt and compute time.
/// Its receipt type cannot enter any current-cohort or signed-execution API.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HistoricalProductTemporalEvaluationV2 {
    pub(super) original_bytes: Vec<u8>,
    pub(super) receipt: ProductTemporalEvaluationReceiptV1,
    pub(super) raw_inputs_digest: Digest32,
    pub(super) attempt_id: u32,
    pub(super) input_origin: ProductEvaluationInputOriginV1,
    pub(super) compute_ns: u64,
    pub(super) delivery: ProductEvaluationResultDeliveryV2,
    pub(super) anchor: ProductInputRetentionAnchorV1,
}

impl HistoricalProductTemporalEvaluationV2 {
    #[must_use]
    pub fn receipt(&self) -> &HistoricalProductTemporalReceiptV1 {
        &self.receipt
    }
    #[must_use]
    pub fn raw_inputs_digest(&self) -> Digest32 {
        self.raw_inputs_digest
    }
    #[must_use]
    pub fn attempt_id(&self) -> u32 {
        self.attempt_id
    }
    #[must_use]
    pub fn input_origin(&self) -> ProductEvaluationInputOriginV1 {
        self.input_origin
    }
    /// Original evaluator time only; historical reads preserve this value.
    #[must_use]
    pub fn compute_ns(&self) -> u64 {
        self.compute_ns
    }
    #[must_use]
    pub fn delivery(&self) -> ProductEvaluationResultDeliveryV2 {
        self.delivery
    }
    /// Current confirmed journal diagnostic, not the old result's original head.
    #[must_use]
    pub fn anchor(&self) -> ProductInputRetentionAnchorV1 {
        self.anchor
    }

    /// Exact independently acknowledged result bytes, not a newly encoded receipt.
    #[must_use]
    pub fn original_bytes(&self) -> &[u8] {
        &self.original_bytes
    }
}

/// Read-only custody of an original journal under its actual independent anchor.
pub struct HistoricalProductEvaluationV2<A> {
    pub(super) journal: FileProductEvaluationJournalV2,
    pub(super) job: Digest32,
    pub(super) policy: ProductEvaluationRetentionPolicyV2,
    pub(super) authority: A,
    pub(super) acknowledged: HoldoutAnchorV1,
    pub(super) poisoned: bool,
}

impl<A: HoldoutAnchorAuthorityV1> HistoricalProductEvaluationV2<A> {
    /// Local diagnostics may include an unacknowledged tail; they are not work receipts.
    #[must_use]
    pub fn anchor(&self) -> ProductInputRetentionAnchorV1 {
        let anchor = self.journal.anchor();
        ProductInputRetentionAnchorV1 {
            sequence: anchor.sequence,
            head: anchor.head,
        }
    }
    #[must_use]
    pub fn raw_inputs_digest(&self) -> Option<Digest32> {
        self.journal.raw_inputs_digest()
    }
    #[must_use]
    pub fn recorded_compute_attempts(&self) -> u32 {
        self.journal.status().started_attempts
    }
    #[must_use]
    pub fn unknown_compute_attempts(&self) -> usize {
        self.journal
            .attempts()
            .iter()
            .filter(|attempt| attempt.finished.is_none())
            .count()
    }
    #[must_use]
    pub fn latest_compute_unfinished(&self) -> bool {
        matches!(
            self.journal.status().status,
            ProductInputJournalStatusV1::Computing { .. }
        )
    }
    #[must_use]
    pub fn is_indeterminate(&self) -> bool {
        self.poisoned || self.journal.status().poisoned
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

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Recover one explicitly named original numeric profile. No V1 input
    /// journal, current-cohort result, unknown tail or profile is migrated.
    pub fn recover_historical_retained_evaluation_v2<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        request: &HistoricalProductEvaluationRequestV1<'_>,
        policy: ProductEvaluationRetentionPolicyV2,
    ) -> Result<HistoricalProductEvaluationV2<A>, ProductInputRetentionErrorV1> {
        let job = bindings::result_job(self.holdout.immutable_binding(), request, policy)?;
        let ProductInputRetentionStorageV1 {
            file,
            mut authority,
        } = storage;
        let (acknowledged, exact) = bindings::exact_anchor(
            &mut authority,
            job,
            "missing result authority anchor",
            "result authority anchor",
        )?;
        let journal = FileProductEvaluationJournalV2::recover(
            file,
            job,
            bindings::result_journal_limits(policy, request.product_plan)?,
            exact,
        )?;
        if journal.anchor() != exact {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        Ok(HistoricalProductEvaluationV2 {
            journal,
            job,
            policy,
            authority,
            acknowledged,
            poisoned: false,
        })
    }

    /// Read the complete original result and first-attempt metadata through the
    /// same actual fenced holdout owner and independently acknowledged journal.
    /// It cannot call a provider, estimator, signer, append or current qualifier.
    pub fn read_historical_retained_temporal_comparison_v2<A: HoldoutAnchorAuthorityV1>(
        &mut self,
        request: &HistoricalProductEvaluationRequestV1<'_>,
        retained: &mut HistoricalProductEvaluationV2<A>,
    ) -> Result<Option<HistoricalProductTemporalEvaluationV2>, ProductInputRetentionErrorV1> {
        if bindings::result_job(self.holdout.immutable_binding(), request, retained.policy)?
            != retained.job
        {
            return Err(ProductInputRetentionErrorV1::Binding("retained result job"));
        }
        retained.ensure_current()?;
        if retained.journal.result().is_none() {
            return Ok(None);
        }
        let consumed = self
            .holdout
            .confirm_consumption(&request.product_plan.frozen_plan)
            .map_err(ProductEvaluationError::from)?
            .ok_or(ProductInputRetentionErrorV1::Binding(
                "missing original consumption",
            ))?;
        if retained.journal.consumption_digest() != Some(consumed.receipt().record_digest) {
            return Err(ProductInputRetentionErrorV1::Binding(
                "original consumption",
            ));
        }
        let stored = retained
            .journal
            .result()
            .ok_or(ProductInputRetentionErrorV1::Binding(
                "missing complete result",
            ))?;
        let receipt = result_codec::decode(
            stored.bytes,
            bindings::result_codec_limits(retained.policy, request.product_plan)?,
        )?;
        if &receipt.holdout != consumed.receipt() {
            return Err(ProductInputRetentionErrorV1::Binding(
                "complete original holdout acknowledgment",
            ));
        }
        if &receipt.product_plan != request.product_plan
            || receipt.candidate.evaluation_id != request.candidate_plan.evaluation_id
            || receipt.baseline.evaluation_id != request.baseline_plan.evaluation_id
            || receipt.candidate.plan_digest != request.candidate_plan.plan_digest
            || receipt.baseline.plan_digest != request.baseline_plan.plan_digest
            || receipt.execution_digest != stored.execution_digest
            || Some(stored.raw_inputs_digest) != retained.journal.raw_inputs_digest()
        {
            return Err(ProductInputRetentionErrorV1::Binding(
                "complete retained result",
            ));
        }
        if receipt.numeric_profile()? != request.numeric_profile {
            return Err(ProductInputRetentionErrorV1::Binding(
                "retained result numeric profile",
            ));
        }
        Ok(Some(HistoricalProductTemporalEvaluationV2 {
            receipt,
            original_bytes: stored.bytes.to_vec(),
            raw_inputs_digest: stored.raw_inputs_digest,
            attempt_id: stored.attempt_id,
            input_origin: match stored.origin {
                StoredInputOriginV2::FreshProvider => ProductEvaluationInputOriginV1::FreshProvider,
                StoredInputOriginV2::RetainedInputs => {
                    ProductEvaluationInputOriginV1::RetainedInputs
                }
            },
            compute_ns: stored.measured_ns,
            delivery: ProductEvaluationResultDeliveryV2::HistoricalReadback,
            anchor: retained.anchor(),
        }))
    }
}
