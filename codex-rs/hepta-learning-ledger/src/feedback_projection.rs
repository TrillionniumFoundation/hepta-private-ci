//! Bounded reconstruction from the sole writer's witnessed, current dataset.
//!
//! This is a pure feedback projection, not prediction-intent persistence or
//! exactly-once model execution. A corrected cut is rebuilt from the initial
//! state; it does not preserve a historical online-regret claim.

use std::collections::BTreeMap;
use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::LedgerWriter;
use super::ProductionLedgerError;
use crate::AuthenticatedDecisionRecordV2;
use crate::AuthenticatedOutcomeRecordV2;
use crate::AuthenticatedOutcomeTerminality;
use crate::DatasetSnapshotReceiptV3;
use crate::LedgerAnchor;
use crate::LedgerEvent;
use crate::verify_dataset_snapshot_receipt_against_ledger_v3;

/// Host-pinned interpretation of a pure replay. Digests describe the supplied
/// rule and initial state; this API cannot authenticate arbitrary Rust code.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct FeedbackReplayProfileV1 {
    pub maximum_records: usize,
    pub unit_profile_digest: Digest32,
    pub learning_rule_digest: Digest32,
    pub initial_state_digest: Digest32,
}

/// Borrowed facts admitted by the original writer, never a use capability.
pub struct TerminalFeedbackSampleV1<'a> {
    pub decision: &'a AuthenticatedDecisionRecordV2,
    pub outcome: &'a AuthenticatedOutcomeRecordV2,
    pub decision_event_digest: Digest32,
    pub outcome_event_digest: Digest32,
    pub value: FixedQ32,
}

/// Rebuildable data only. Any later ledger append requires a new frozen cut and
/// replay before claiming this is current. This grants no model/source access,
/// adoption, payment or authority to perform effects in a callback.
#[derive(Debug, Eq, PartialEq)]
pub struct TerminalFeedbackProjectionV1<S> {
    pub state: S,
    pub profile: FeedbackReplayProfileV1,
    pub anchor: LedgerAnchor,
    pub dataset_digest: Digest32,
    pub terminal_feedback: usize,
    pub pending_outcomes: u32,
    pub censored_outcomes: u32,
}

#[derive(Debug)]
pub enum FeedbackProjectionError<E> {
    Ledger(ProductionLedgerError),
    Callback(E),
}

impl<E: fmt::Debug> fmt::Display for FeedbackProjectionError<E> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl<E: fmt::Debug> Error for FeedbackProjectionError<E> {}

impl<E> From<ProductionLedgerError> for FeedbackProjectionError<E> {
    fn from(value: ProductionLedgerError) -> Self {
        Self::Ledger(value)
    }
}

impl LedgerWriter {
    /// Rebuild state from one complete current dataset, in terminal-record order.
    ///
    /// Preflight checks every record and unit before invoking `fold`. Missing,
    /// pending and censored outcomes never become labels. Duplicate appends use
    /// the existing writer's identity rules and cannot add another sample.
    ///
    /// `initial_state` must be the profile's original seed, not a prior result.
    /// `fold` must be deterministic, bounded and free of external side effects;
    /// reconstructing after a crash may call it again. It must not dispatch a
    /// model, train externally, persist a second authority or issue rewards.
    /// A callback error drops the partial state and returns no projection.
    /// Rust does not enforce purity: prohibited external effects are not rolled back.
    ///
    /// The host still authorizes source/model use. This profile caps the entire
    /// ledger at 4096 records before cloning or replaying it; it is not an
    /// unbounded streaming cursor or a claim about callback memory/CPU costs.
    pub fn rebuild_terminal_feedback_v1<S, E>(
        &self,
        dataset: &DatasetSnapshotReceiptV3,
        profile: FeedbackReplayProfileV1,
        now: u64,
        initial_state: S,
        mut fold: impl FnMut(S, TerminalFeedbackSampleV1<'_>) -> Result<S, E>,
    ) -> Result<TerminalFeedbackProjectionV1<S>, FeedbackProjectionError<E>> {
        if !(1..=4096).contains(&profile.maximum_records)
            || profile.unit_profile_digest.is_zero()
            || profile.learning_rule_digest.is_zero()
            || profile.initial_state_digest.is_zero()
        {
            return Err(ProductionLedgerError::Binding("feedback replay profile").into());
        }
        let core = self.backend.core().map_err(ProductionLedgerError::from)?;
        if core.records().len() > profile.maximum_records
            || dataset.snapshot.source_record_digests.len() > profile.maximum_records
        {
            return Err(ProductionLedgerError::Binding("feedback replay record bound").into());
        }
        let frontier = self
            .backend
            .frontier()
            .map_err(ProductionLedgerError::from)?;
        if frontier
            != self
                .witness
                .frontier()
                .map_err(ProductionLedgerError::from)?
        {
            return Err(ProductionLedgerError::WitnessLag.into());
        }
        if dataset.snapshot.objective_digest != self.verifier().objective_digest() {
            return Err(ProductionLedgerError::Binding("feedback replay objective").into());
        }
        verify_dataset_snapshot_receipt_against_ledger_v3(dataset, &self.snapshot()?, now)
            .map_err(ProductionLedgerError::from)?;
        let records = self.read_dataset_records(dataset, now)?;
        let mut decisions = BTreeMap::new();
        for record in &records {
            if let LedgerEvent::AuthenticatedDecisionV2(decision) = &record.event {
                decisions.insert(&decision.episode_id, (record.event_digest, decision));
            }
        }
        let mut samples = Vec::new();
        for record in &records {
            if let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &record.event {
                if outcome.unit_profile_digest != profile.unit_profile_digest {
                    return Err(ProductionLedgerError::Binding("feedback replay units").into());
                }
                if outcome.terminality == AuthenticatedOutcomeTerminality::Terminal {
                    let (decision_event_digest, decision) = decisions
                        .get(&outcome.episode_id)
                        .ok_or(ProductionLedgerError::AuthenticatedDecisionRequired)?;
                    let value = outcome
                        .value
                        .ok_or(ProductionLedgerError::Binding("feedback terminal value"))?;
                    samples.push(TerminalFeedbackSampleV1 {
                        decision,
                        outcome,
                        decision_event_digest: *decision_event_digest,
                        outcome_event_digest: record.event_digest,
                        value,
                    });
                }
            }
        }
        let terminal_feedback = samples.len();
        let mut state = initial_state;
        for sample in samples {
            state = fold(state, sample).map_err(FeedbackProjectionError::Callback)?;
        }
        Ok(TerminalFeedbackProjectionV1 {
            state,
            profile,
            anchor: frontier.anchor,
            dataset_digest: dataset.snapshot.dataset_digest,
            terminal_feedback,
            pending_outcomes: dataset.snapshot.pending_outcomes,
            censored_outcomes: dataset.snapshot.censored_outcomes,
        })
    }
}
