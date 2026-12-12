//! Input/target separation over the sole writer's current authenticated facts.
//!
//! Context commitments are not raw features or source-use permissions. Native
//! capture and Memory Replay authorization must still be checked by their owner.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::LedgerWriter;
use super::ProductionLedgerError;
use crate::AuthenticatedDecisionRecordV2;
use crate::AuthenticatedOutcomeRecordV2;
use crate::AuthenticatedOutcomeTerminality;
use crate::DatasetSnapshotReceiptV3;
use crate::LedgerEvent;
use crate::LedgerWitnessFrontier;
use crate::verify_dataset_snapshot_receipt_against_ledger_v3;

/// Decision-side context only: the teacher's chosen action, chosen propensity,
/// output, utility and observation metadata are absent from this input view.
/// Decision support is excluded too: production shadow support incorporates the
/// intuition receipt and can therefore commit to the selected action.
/// The original Generator attests the commitments; this view cannot prove their
/// real-world timing or decode them into an encoder input.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct LearningEpisodeInputV1<'a> {
    pub run_snapshot_digest: Digest32,
    pub objective_digest: Digest32,
    pub policy_digest: Digest32,
    pub candidate_ids: &'a [StableId],
    pub candidate_completeness_digest: Digest32,
}

/// Immutable owner-derived episode. No JSON constructor authenticates a row.
/// IDs remain outside the model input; event digests bind the original signed
/// Generator and Observer records, including exact Q32 chosen propensity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnerLearningEpisodeV1 {
    decision: AuthenticatedDecisionRecordV2,
    decision_event_digest: Digest32,
    outcome: Option<(AuthenticatedOutcomeRecordV2, Digest32)>,
}

impl OwnerLearningEpisodeV1 {
    #[must_use]
    pub fn input(&self) -> LearningEpisodeInputV1<'_> {
        LearningEpisodeInputV1 {
            run_snapshot_digest: self.decision.run_snapshot_digest,
            objective_digest: self.decision.objective_digest,
            policy_digest: self.decision.policy_digest,
            candidate_ids: &self.decision.candidate_ids,
            candidate_completeness_digest: self.decision.candidate_completeness_digest,
        }
    }

    /// Target-side teacher facts, never an inferred full behavior distribution.
    /// Unknown probabilities for unchosen actions remain unavailable.
    #[must_use]
    pub fn teacher_decision(&self) -> &AuthenticatedDecisionRecordV2 {
        &self.decision
    }

    #[must_use]
    pub const fn decision_event_digest(&self) -> Digest32 {
        self.decision_event_digest
    }

    /// None means no active observation in this cut. Pending/censored records
    /// retain their terminality, reason, units, watermark and correction lineage.
    /// Revoking a label removes it from a rebuilt cut rather than making it zero.
    #[must_use]
    pub fn current_outcome(&self) -> Option<(&AuthenticatedOutcomeRecordV2, Digest32)> {
        self.outcome
            .as_ref()
            .map(|(record, digest)| (record, *digest))
    }

    /// Only a terminal, actually observed value can be a scalar learning label.
    /// A caller must separately interpret its original unit profile.
    #[must_use]
    pub fn terminal_value(&self) -> Option<FixedQ32> {
        self.outcome.as_ref().and_then(|(record, _)| {
            if record.terminality == AuthenticatedOutcomeTerminality::Terminal {
                record.value
            } else {
                None
            }
        })
    }
}

/// A bounded rebuild from one exact witnessed cut, in original Decision order.
/// It is historical data, not a source/model capability or an adoption receipt.
/// Any later append requires a fresh freeze and rebuild before current use.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnerLearningEpisodeProjectionV1 {
    dataset: DatasetSnapshotReceiptV3,
    frontier: LedgerWitnessFrontier,
    maximum_records: usize,
    episodes: Vec<OwnerLearningEpisodeV1>,
}

impl OwnerLearningEpisodeProjectionV1 {
    #[must_use]
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.dataset
    }

    #[must_use]
    pub fn episodes(&self) -> &[OwnerLearningEpisodeV1] {
        &self.episodes
    }

    /// Recheck the owner-held cut and current objective immediately before use.
    /// This intentionally refuses stale cuts even after unrelated appends.
    pub fn revalidate(&self, writer: &LedgerWriter, now: u64) -> Result<(), ProductionLedgerError> {
        if writer.backend.core()?.records().len() > self.maximum_records
            || writer.verifier().objective_digest() != self.dataset.snapshot.objective_digest
            || writer.backend.frontier()? != self.frontier
            || writer.witness.frontier()? != self.frontier
        {
            return Err(ProductionLedgerError::Binding(
                "episode projection current cut",
            ));
        }
        writer.revalidate_dataset_snapshot(&self.dataset, now)
    }
}

impl LedgerWriter {
    /// Rebuild authenticated episodes without training, model execution or
    /// external effects. Existing admission, correction, revocation and witness
    /// rules remain authoritative; arbitrary protocol JSON is never an input.
    /// This consumes no holdout and manufactures neither labels nor propensities.
    pub fn rebuild_learning_episodes_v1(
        &self,
        dataset: &DatasetSnapshotReceiptV3,
        maximum_records: usize,
        now: u64,
    ) -> Result<OwnerLearningEpisodeProjectionV1, ProductionLedgerError> {
        if !(1..=4096).contains(&maximum_records)
            || self.backend.core()?.records().len() > maximum_records
            || dataset.snapshot.source_record_digests.len() > maximum_records
            || dataset.snapshot.objective_digest != self.verifier().objective_digest()
        {
            return Err(ProductionLedgerError::Binding(
                "episode projection bounds/objective",
            ));
        }
        let frontier = self.backend.frontier()?;
        if frontier != self.witness.frontier()? {
            return Err(ProductionLedgerError::WitnessLag);
        }
        verify_dataset_snapshot_receipt_against_ledger_v3(dataset, &self.snapshot()?, now)?;
        let records = self.read_dataset_records(dataset, now)?;
        let mut indices = BTreeMap::new();
        let mut episodes = Vec::new();
        for record in &records {
            match &record.event {
                LedgerEvent::AuthenticatedDecisionV2(decision) => {
                    if indices
                        .insert(decision.episode_id.clone(), episodes.len())
                        .is_some()
                    {
                        return Err(ProductionLedgerError::Binding("duplicate episode Decision"));
                    }
                    episodes.push(OwnerLearningEpisodeV1 {
                        decision: decision.clone(),
                        decision_event_digest: record.event_digest,
                        outcome: None,
                    });
                }
                LedgerEvent::Decision(_) | LedgerEvent::Outcome(_) => {
                    return Err(ProductionLedgerError::AuthenticatedDecisionRequired);
                }
                LedgerEvent::RetrievalAssignment(_)
                | LedgerEvent::Credit(_)
                | LedgerEvent::PromptDelivery(_)
                | LedgerEvent::Revocation(_)
                | LedgerEvent::AuthenticatedOutcomeV2(_)
                | LedgerEvent::CreditBatchV2(_)
                | LedgerEvent::UnlearningLineageV1(_) => {}
            }
        }
        for record in &records {
            if let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &record.event {
                let index = indices
                    .get(&outcome.episode_id)
                    .ok_or(ProductionLedgerError::AuthenticatedDecisionRequired)?;
                let episode = &mut episodes[*index];
                if episode.outcome.is_some()
                    || (outcome.terminality == AuthenticatedOutcomeTerminality::Terminal
                        && (outcome.value.is_none() || outcome.observed_at.is_none()))
                {
                    return Err(ProductionLedgerError::Binding("episode current outcome"));
                }
                episode.outcome = Some((outcome.clone(), record.event_digest));
            }
        }
        Ok(OwnerLearningEpisodeProjectionV1 {
            dataset: dataset.clone(),
            frontier,
            maximum_records,
            episodes,
        })
    }
}
