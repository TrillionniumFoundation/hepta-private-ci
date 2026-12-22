//! Read-only verification of the original retrieval-to-outcome relation.
//! Both existing owners remain borrowed. This observation grants no dataset,
//! reward interpretation, model use, learning, or write authority.

use codex_hepta_cognitive_types::retrieval_assignment_record_id_v2;
use codex_hepta_types::Digest32;

use super::HistoricalAppendStateV1;
use super::LedgerWriter;
use super::ProductionLedgerError;
use super::VerifiedRetrievalAssignmentV1;
use super::ensure_independent_from_decision;
use super::outcome_signing_payload_v2;
use super::validate_outcome_time;
use super::validate_witness_state;
use crate::AuthenticatedOutcomeV1;
use crate::LearningEvidenceRoleV1;
use crate::LedgerEvent;
use crate::LedgerRecord;
use crate::LedgerWitnessFrontier;
use crate::SignedLearningEvidenceV1;

#[path = "retrieval_outcome_relation_wire.rs"]
mod wire;

/// Original transport claims and signed append intent, awaiting owner checks.
pub struct RetrievalOutcomeRelationRequestV1<'claim> {
    pub capture_bytes: &'claim [u8],
    pub outcome_predecessor: Digest32,
    pub outcome: &'claim AuthenticatedOutcomeV1,
    pub outcome_evidence: &'claim SignedLearningEvidenceV1,
    pub relation_evidence: &'claim SignedLearningEvidenceV1,
}

/// Current facts borrowing two independently witnessed owners. There is no
/// public constructor, deserializer, or cross-store transaction claim.
/// Copied digests are historical evidence; later use requires fresh owner reads.
#[derive(Debug)]
pub struct VerifiedRetrievalOutcomeRelationV1<'owner> {
    retrieval: VerifiedRetrievalAssignmentV1<'owner>,
    decision_record: &'owner LedgerRecord,
    outcome_record: &'owner LedgerRecord,
    learning_binding: Digest32,
    learning_witness: LedgerWitnessFrontier,
    capture_digest: Digest32,
    relation_digest: Digest32,
    verified_at: u64,
}

impl<'owner> VerifiedRetrievalOutcomeRelationV1<'owner> {
    #[must_use]
    pub fn retrieval(&self) -> &VerifiedRetrievalAssignmentV1<'owner> {
        &self.retrieval
    }
    #[must_use]
    pub fn decision_record(&self) -> &LedgerRecord {
        self.decision_record
    }
    #[must_use]
    pub fn outcome_record(&self) -> &LedgerRecord {
        self.outcome_record
    }
    #[must_use]
    pub fn learning_ledger_binding_digest(&self) -> Digest32 {
        self.learning_binding
    }
    #[must_use]
    pub fn learning_witness(&self) -> LedgerWitnessFrontier {
        self.learning_witness
    }
    #[must_use]
    pub fn capture_digest(&self) -> Digest32 {
        self.capture_digest
    }
    #[must_use]
    pub fn relation_digest(&self) -> Digest32 {
        self.relation_digest
    }
    #[must_use]
    pub fn verified_at(&self) -> u64 {
        self.verified_at
    }
}

impl LedgerWriter {
    /// Recheck the exact active Decision, Outcome and retrieval assignment.
    ///
    /// Both original Observer signatures must pass the current verifier at now.
    /// Historical recovery cannot bypass that check. This performs no append,
    /// witness repair, whole-ledger clone, external effect or dataset freeze.
    /// Pending and censored outcomes retain their explicit original states.
    pub fn current_retrieval_outcome_relation<'owner>(
        &'owner self,
        retrieval_owner: &'owner LedgerWriter,
        request: RetrievalOutcomeRelationRequestV1<'_>,
        now: u64,
    ) -> Result<VerifiedRetrievalOutcomeRelationV1<'owner>, ProductionLedgerError> {
        let capture = wire::decode(request.capture_bytes)?;
        let selector = &capture.wire.retrieval.selector;
        let learning_binding = wire::digest(&capture.wire.learning_ledger_binding_digest)?;
        if self.backend.binding() != learning_binding {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation learning owner",
            ));
        }
        let expected_id = retrieval_assignment_record_id_v2(
            selector.owner_agent_id.as_str(),
            selector.owner_generation,
            selector.original_request_id,
            wire::digest(&selector.publication_id)?,
        )
        .map_err(|_| ProductionLedgerError::Binding("retrieval relation publication identity"))?;
        if expected_id.as_str() != selector.record_id {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation publication identity",
            ));
        }
        let retrieval = retrieval_owner.current_retrieval_assignment(
            wire::digest(&selector.ledger_binding_digest)?,
            &expected_id,
            wire::digest(&selector.event_digest)?,
        )?;
        let row = retrieval.record();
        let assignment = retrieval.assignment();
        if row.sequence.get() != selector.sequence
            || row.predecessor_chain_digest.to_string() != selector.predecessor_chain_digest
            || row.chain_digest.to_string() != selector.chain_digest
            || assignment.episode_id.as_str() != selector.episode_id
            || assignment.context_exposed != selector.context_exposed
            || assignment
                .published_context_digest
                .map(|value| value.to_string())
                != selector.published_context_digest
        {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation original assignment",
            ));
        }
        let observed = &capture.wire.retrieval;
        let index = usize::try_from(observed.witness_sequence - 1)
            .map_err(|_| ProductionLedgerError::WitnessLag)?;
        let original_frontier = retrieval_owner
            .backend
            .core()?
            .records()
            .get(index)
            .ok_or(ProductionLedgerError::WitnessLag)?;
        if observed.witness_sequence > retrieval.witness().anchor.sequence
            || original_frontier.chain_digest.to_string() != observed.witness_chain_digest
        {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation original witness prefix",
            ));
        }

        let capture_digest = Digest32::of_bytes(request.capture_bytes);
        if request.outcome.episode_id != capture.terminal.run_id
            || request.outcome.support_digest != capture_digest
        {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation Outcome support",
            ));
        }
        let payload = outcome_signing_payload_v2(request.outcome);
        let relation = wire::relation_payload(capture_digest, Digest32::of_bytes(&payload));
        let observer = self.verifier().verify(
            LearningEvidenceRoleV1::Observer,
            request.outcome_evidence,
            &payload,
            now,
        )?;
        let relation_observer = self.verifier().verify(
            LearningEvidenceRoleV1::Observer,
            request.relation_evidence,
            &relation,
            now,
        )?;
        if observer.principal() != &request.outcome.observer
            || observer.principal() != relation_observer.principal()
            || observer.controller_id() != relation_observer.controller_id()
        {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation Observer identity",
            ));
        }
        validate_outcome_time(request.outcome, now)?;
        let historical = self
            .historical_outcome_receipt(
                request.outcome_predecessor,
                request.outcome,
                request.outcome_evidence,
            )?
            .ok_or(ProductionLedgerError::Binding(
                "retrieval relation durable Outcome missing",
            ))?;
        if historical.state != HistoricalAppendStateV1::WitnessAcknowledged {
            return Err(ProductionLedgerError::WitnessLag);
        }

        let core = self.backend.core()?;
        let decision_record = core
            .active_record_by_id(&capture.terminal.decision_id)?
            .ok_or(ProductionLedgerError::Binding(
                "retrieval relation active Decision",
            ))?;
        let LedgerEvent::AuthenticatedDecisionV2(decision) = &decision_record.event else {
            return Err(ProductionLedgerError::AuthenticatedDecisionRequired);
        };
        if decision_record.event_digest != capture.terminal.decision_event
            || decision.episode_id != capture.terminal.run_id
            || decision.support_digest != capture.terminal.decision_support
            || decision.run_snapshot_digest != capture.terminal.decision_snapshot
            || decision.objective_digest != self.verifier().objective_digest()
        {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation original Decision",
            ));
        }
        ensure_independent_from_decision(decision, &observer)?;
        let outcome_record = core
            .active_record_by_id(&request.outcome.record_id)?
            .ok_or(ProductionLedgerError::Binding(
                "retrieval relation active Outcome",
            ))?;
        let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &outcome_record.event else {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation Outcome type",
            ));
        };
        if outcome_record.event_digest != historical.append.event_digest
            || outcome.observer_controller_id != *observer.controller_id()
            || outcome_record.sequence.get() <= decision_record.sequence.get()
        {
            return Err(ProductionLedgerError::Binding(
                "retrieval relation original Outcome",
            ));
        }
        let learning_witness = self.witness.frontier()?;
        validate_witness_state(core.records(), self.backend.frontier()?, learning_witness)?;
        if outcome_record.sequence.get() > learning_witness.anchor.sequence
            || decision_record.sequence.get() > learning_witness.anchor.sequence
            || learning_witness != historical.witness
        {
            return Err(ProductionLedgerError::WitnessLag);
        }
        let retrieval_witness = retrieval_owner.witness.frontier()?;
        validate_witness_state(
            retrieval_owner.backend.core()?.records(),
            retrieval_owner.backend.frontier()?,
            retrieval_witness,
        )?;
        if retrieval_witness != retrieval.witness() {
            return Err(ProductionLedgerError::WitnessLag);
        }
        Ok(VerifiedRetrievalOutcomeRelationV1 {
            retrieval,
            decision_record,
            outcome_record,
            learning_binding,
            learning_witness,
            capture_digest,
            relation_digest: Digest32::of_bytes(&relation),
            verified_at: now,
        })
    }
}
