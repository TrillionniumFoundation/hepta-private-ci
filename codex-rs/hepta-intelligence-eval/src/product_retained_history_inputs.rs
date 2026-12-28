//! Historical V1 input diagnostics, with no provider or computation entry.

use super::*;
use crate::product_input_journal::FileProductInputJournalV1;
use crate::product_input_journal::ProductInputJournalStatusV1;

/// A snapshot of exact acknowledged original bytes. It is deliberately not a
/// RetainedProductEvaluationInputsV1 and cannot enter a current compute method.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HistoricalProductEvaluationInputsV1 {
    anchor: ProductInputRetentionAnchorV1,
    raw_inputs_digest: Option<Digest32>,
    recorded_compute_attempts: u32,
    unknown_compute_attempts: usize,
    latest_compute_unfinished: bool,
}

impl HistoricalProductEvaluationInputsV1 {
    #[must_use]
    pub fn anchor(&self) -> ProductInputRetentionAnchorV1 {
        self.anchor
    }

    #[must_use]
    pub fn raw_inputs_digest(&self) -> Option<Digest32> {
        self.raw_inputs_digest
    }

    #[must_use]
    pub fn recorded_compute_attempts(&self) -> u32 {
        self.recorded_compute_attempts
    }

    #[must_use]
    pub fn unknown_compute_attempts(&self) -> usize {
        self.unknown_compute_attempts
    }

    #[must_use]
    pub fn latest_compute_unfinished(&self) -> bool {
        self.latest_compute_unfinished
    }
}

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Read only the explicitly selected original pre-cohort input job.
    /// Current source-use permission, a provider release and a new compute
    /// attempt cannot be inferred from this historical snapshot.
    pub fn recover_historical_retained_inputs_v1<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        request: &HistoricalProductEvaluationRequestV1<'_>,
        policy: ProductInputRetentionPolicyV1,
    ) -> Result<HistoricalProductEvaluationInputsV1, ProductInputRetentionErrorV1> {
        let job = bindings::input_job(self.holdout.immutable_binding(), request, policy)?;
        let ProductInputRetentionStorageV1 {
            file,
            mut authority,
        } = storage;
        let (_, exact) = bindings::exact_anchor(
            &mut authority,
            job,
            "missing input authority anchor",
            "input authority anchor",
        )?;
        let journal = FileProductInputJournalV1::recover(
            file,
            job,
            bindings::input_journal_limits(policy.limits)?,
            exact,
        )?;
        if journal.anchor() != exact {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        Ok(HistoricalProductEvaluationInputsV1 {
            anchor: ProductInputRetentionAnchorV1 {
                sequence: exact.sequence,
                head: exact.head,
            },
            raw_inputs_digest: journal.input_bytes().map(Digest32::of_bytes),
            recorded_compute_attempts: journal.status().started_attempts,
            unknown_compute_attempts: journal
                .attempts()
                .iter()
                .filter(|attempt| attempt.finished.is_none())
                .count(),
            latest_compute_unfinished: matches!(
                journal.status().status,
                ProductInputJournalStatusV1::Computing { .. }
            ),
        })
    }
}
