//! Read-only, current-owner Decision facts before an Outcome exists.
//!
//! This is not a DatasetSnapshotReceiptV3, source-use permission, training
//! capability or utility label. Historical facts inherit the existing writer
//! admission and recovery trust assumptions; this view does not reauthenticate
//! persisted historical signatures. Memory Replay and a real learner still require
//! their own admission. The reward-oriented dataset contract is unchanged.

use codex_hepta_types::Digest32;

use super::LearningEpisodeInputV1;
use super::LedgerWriter;
use super::ProductionLedgerError;
use crate::AuthenticatedDecisionRecordV2;
use crate::LedgerEvent;
use crate::LedgerWitnessFrontier;

/// Immutable historical Generator facts with input and teacher target separated.
/// Only the existing LedgerWriter constructs this view from active records.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnerLearningDecisionV1 {
    decision: AuthenticatedDecisionRecordV2,
    decision_event_digest: Digest32,
}

impl OwnerLearningDecisionV1 {
    /// Context commitments only. Their timing and raw body require their source
    /// owner; the chosen action, propensity and postdecision support stay out.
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

    /// Preserve the attested chosen action and exact chosen propensity. This
    /// does not manufacture probabilities for any unchosen teacher action.
    #[must_use]
    pub fn teacher_decision(&self) -> &AuthenticatedDecisionRecordV2 {
        &self.decision
    }

    #[must_use]
    pub const fn decision_event_digest(&self) -> Digest32 {
        self.decision_event_digest
    }
}

/// A bounded, owner-constructed read view in original source sequence order.
/// It has no serialized constructor and cannot become a reward dataset receipt.
/// Revalidation is required before current use; copied data are not revocable.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnerLearningDecisionProjectionV1 {
    ledger_binding_digest: Digest32,
    trust_distribution_digest: Digest32,
    trust_generation: u64,
    objective_digest: Digest32,
    frontier: LedgerWitnessFrontier,
    maximum_records: usize,
    decisions: Vec<OwnerLearningDecisionV1>,
}

impl OwnerLearningDecisionProjectionV1 {
    /// The durable logical ledger identity; independent of request ids and cut.
    #[must_use]
    pub const fn ledger_binding_digest(&self) -> Digest32 {
        self.ledger_binding_digest
    }

    /// Canonical commitment to this owner-read bounded view. It is a binding,
    /// not a reward dataset, new signature, capability or atomic source lease.
    #[must_use]
    pub fn binding_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning-decision-projection.v1\0".to_vec();
        bytes.extend_from_slice(self.ledger_binding_digest.as_array());
        bytes.extend_from_slice(self.trust_distribution_digest.as_array());
        bytes.extend_from_slice(&self.trust_generation.to_be_bytes());
        bytes.extend_from_slice(self.objective_digest.as_array());
        bytes.extend_from_slice(&self.frontier.anchor.sequence.to_be_bytes());
        bytes.extend_from_slice(self.frontier.anchor.chain_digest.as_array());
        match self.frontier.segment {
            None => bytes.push(0),
            Some(segment) => {
                bytes.push(1);
                bytes.extend_from_slice(&(segment as u64).to_be_bytes());
            }
        }
        bytes.push(u8::from(self.frontier.sealed));
        bytes.extend_from_slice(&(self.maximum_records as u64).to_be_bytes());
        bytes.extend_from_slice(&(self.decisions.len() as u64).to_be_bytes());
        for decision in &self.decisions {
            bytes.extend_from_slice(decision.decision_event_digest().as_array());
        }
        Digest32::of_bytes(&bytes)
    }

    #[must_use]
    pub fn decisions(&self) -> &[OwnerLearningDecisionV1] {
        &self.decisions
    }

    /// Recheck the same logical ledger, complete current cut, witness and trust
    /// distribution. This is not a lease over another owner's source data or a
    /// new verification of historical signer expiry at the current wall clock.
    pub fn revalidate(&self, writer: &LedgerWriter) -> Result<(), ProductionLedgerError> {
        let core = writer.backend.core()?;
        if writer.backend.binding() != self.ledger_binding_digest
            || writer.trust_distribution_digest() != self.trust_distribution_digest
            || writer.trust_generation() != self.trust_generation
            || writer.verifier().objective_digest() != self.objective_digest
            || core.records().len() > self.maximum_records
            || writer.backend.frontier()? != self.frontier
            || writer.witness.frontier()? != self.frontier
        {
            return Err(ProductionLedgerError::Binding(
                "Decision supervision current owner/cut",
            ));
        }
        for decision in &self.decisions {
            if core
                .active_record_by_digest(&decision.decision_event_digest)?
                .is_none()
            {
                return Err(ProductionLedgerError::Binding(
                    "Decision supervision source inactive",
                ));
            }
        }
        Ok(())
    }
}

impl LedgerWriter {
    /// Read authenticated, active Decisions for this writer's current objective
    /// without requiring or creating an Observer Outcome. All historical records
    /// count toward the bound; this never silently truncates a cohort. Outcome
    /// admission, dataset freezing and training authorization are unchanged.
    pub fn read_current_learning_decisions_v1(
        &self,
        maximum_records: usize,
    ) -> Result<OwnerLearningDecisionProjectionV1, ProductionLedgerError> {
        let core = self.backend.core()?;
        if !(1..=4096).contains(&maximum_records) || core.records().len() > maximum_records {
            return Err(ProductionLedgerError::Binding(
                "Decision supervision materialization bound",
            ));
        }
        let frontier = self.backend.frontier()?;
        if frontier != self.witness.frontier()? {
            return Err(ProductionLedgerError::WitnessLag);
        }
        let objective_digest = self.verifier().objective_digest();
        let mut active = core.active_records();
        active.sort_unstable_by_key(|record| record.sequence);
        let mut decisions = Vec::new();
        for record in active {
            match &record.event {
                LedgerEvent::AuthenticatedDecisionV2(decision)
                    if decision.objective_digest == objective_digest =>
                {
                    decisions.push(OwnerLearningDecisionV1 {
                        decision: decision.clone(),
                        decision_event_digest: record.event_digest,
                    });
                }
                LedgerEvent::Decision(decision)
                    if decision.objective_digest == objective_digest =>
                {
                    return Err(ProductionLedgerError::AuthenticatedDecisionRequired);
                }
                LedgerEvent::Decision(_)
                | LedgerEvent::AuthenticatedDecisionV2(_)
                | LedgerEvent::Outcome(_)
                | LedgerEvent::AuthenticatedOutcomeV2(_)
                | LedgerEvent::RetrievalAssignment(_)
                | LedgerEvent::Credit(_)
                | LedgerEvent::CreditBatchV2(_)
                | LedgerEvent::PromptDelivery(_)
                | LedgerEvent::Revocation(_)
                | LedgerEvent::UnlearningLineageV1(_) => {}
            }
        }
        if decisions.is_empty() {
            return Err(ProductionLedgerError::AuthenticatedDecisionRequired);
        }
        Ok(OwnerLearningDecisionProjectionV1 {
            ledger_binding_digest: self.backend.binding(),
            trust_distribution_digest: self.trust_distribution_digest(),
            trust_generation: self.trust_generation(),
            objective_digest,
            frontier,
            maximum_records,
            decisions,
        })
    }
}
