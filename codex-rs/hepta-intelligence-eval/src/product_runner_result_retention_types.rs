//! Explicit V2 custody of actual inputs and one complete original result.

use super::*;
use crate::product_input_journal::ProductInputJournalStatusV1;

/// The input/source policy retains its V1 meaning. The additional ceiling is
/// for one encoded result, not each attempt, provider allocation or process RSS.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductEvaluationRetentionPolicyV2 {
    pub input: ProductInputRetentionPolicyV1,
    pub max_result_bytes: usize,
}

impl ProductEvaluationRetentionPolicyV2 {
    pub(super) fn input_codec(self) -> InputCodecLimitsV1 {
        let limits = self.input.limits;
        InputCodecLimitsV1 {
            training_rows: limits.training_rows,
            evaluation_rows: limits.evaluation_rows,
            actions_per_row: limits.actions_per_row,
            action_cells: limits.action_cells,
            snapshot_ids: limits.snapshot_ids,
            future_window_ids: limits.future_window_ids,
            encoded_bytes: limits.encoded_bytes,
        }
    }

    /// A conservative grammar bound checked before consumption. Counts of
    /// evaluator rows are fixed-width integers in a result, not result arrays.
    pub(super) fn result_codec(
        self,
        product: &ProductFrozenEvaluationPlanV1,
    ) -> Result<ResultCodecLimitsV1, ProductInputRetentionErrorV1> {
        let counts = [
            product.metric_roles.len(),
            product.metric_contracts.len(),
            product.metric_sources.len(),
        ];
        if counts.iter().any(|count| !(1..=128).contains(count)) {
            return Err(ProductInputRetentionErrorV1::InvalidPolicy);
        }
        let limits = ResultCodecLimitsV1 {
            max_bytes: self.max_result_bytes,
            metrics: counts.into_iter().max().unwrap_or(0),
            evaluation_rows: 16_384,
            snapshot_ids: self.input.limits.snapshot_ids,
            future_window_ids: self.input.limits.future_window_ids,
        };
        limits.validate()?;
        // Every final metric is derived from one frozen metric source.
        let mut bound = 3072_usize + result_codec::CURRENT_COHORT_ENCODING_EXTRA_BYTES;
        for (count, width) in [
            (counts[0], 139_usize),
            (counts[1], 140),
            (counts[2], 131),
            (counts[2], 204),
            (limits.snapshot_ids, 130),
            (limits.future_window_ids, 130),
        ] {
            bound = count
                .checked_mul(width)
                .and_then(|part| bound.checked_add(part))
                .ok_or(ProductInputRetentionErrorV1::Capacity)?;
        }
        if bound > limits.max_bytes {
            return Err(ProductInputRetentionErrorV1::Capacity);
        }
        Ok(limits)
    }

    pub(super) fn journal(
        self,
        product: &ProductFrozenEvaluationPlanV1,
    ) -> Result<ProductEvaluationJournalLimitsV2, ProductInputRetentionErrorV1> {
        self.result_codec(product)?;
        let max_input_bytes = self.input_codec().maximum_encoded_len()?;
        let max_attempts = self.input.limits.max_recorded_compute_attempts;
        if max_input_bytes > 256 * 1024 * 1024 || !(1..=1024).contains(&max_attempts) {
            return Err(ProductInputRetentionErrorV1::InvalidPolicy);
        }
        Ok(ProductEvaluationJournalLimitsV2 {
            max_input_bytes,
            max_result_bytes: self.max_result_bytes,
            max_attempts,
        })
    }
}

/// HistoricalReadback returns the original stored attempt and compute time.
/// It performs no new evaluator computation and is not new useful-work credit.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductEvaluationResultDeliveryV2 {
    FreshComputation,
    NewRecomputation,
    HistoricalReadback,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetainedProductTemporalEvaluationV2 {
    pub(super) receipt: ProductTemporalEvaluationReceiptV1,
    pub(super) raw_inputs_digest: Digest32,
    pub(super) attempt_id: u32,
    pub(super) input_origin: ProductEvaluationInputOriginV1,
    pub(super) compute_ns: u64,
    pub(super) delivery: ProductEvaluationResultDeliveryV2,
    pub(super) anchor: ProductInputRetentionAnchorV1,
}

impl RetainedProductTemporalEvaluationV2 {
    #[must_use]
    pub fn receipt(&self) -> &ProductTemporalEvaluationReceiptV1 {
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
}

/// V2 has its own journal/job domains. No V1 digest-only result is migrated or
/// reconstructed as a historical result. The host supplies current source-use
/// enforcement and independently authenticated, linearizable authority state.
pub struct RetainedProductEvaluationV2<A> {
    pub(super) journal: FileProductEvaluationJournalV2,
    pub(super) job: Digest32,
    pub(super) policy: ProductEvaluationRetentionPolicyV2,
    pub(super) authority: A,
    pub(super) acknowledged: HoldoutAnchorV1,
    pub(super) poisoned: bool,
}

impl<A: HoldoutAnchorAuthorityV1> RetainedProductEvaluationV2<A> {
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

impl From<ResultCodecErrorV1> for ProductInputRetentionErrorV1 {
    fn from(error: ResultCodecErrorV1) -> Self {
        match error {
            ResultCodecErrorV1::InvalidLimits => Self::InvalidPolicy,
            ResultCodecErrorV1::Capacity => Self::Capacity,
            ResultCodecErrorV1::Encoding => Self::Encoding,
            ResultCodecErrorV1::Allocation => Self::Allocation,
            ResultCodecErrorV1::Integrity(reason) => Self::Binding(reason),
        }
    }
}
