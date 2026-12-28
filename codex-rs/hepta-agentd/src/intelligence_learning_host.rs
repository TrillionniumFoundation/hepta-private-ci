//! Explicit exact-replay recording through the existing product learning owner.
//!
//! This service is not installed into State and grants no model or effect authority.
//! It retains the original signed records and distinguishes historical facts from
//! current admission. Lock order is outbox, then the existing synchronous writer;
//! the writer is released before the resulting outbox row is synchronized.

use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::DurableLedgerError;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerError;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdIntuitionPolicyError;
use crate::AgentdIntuitionPolicyHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::intelligence_learning_outbox::IntelligenceLearningIntentKindV1 as Kind;
use crate::intelligence_learning_outbox::IntelligenceLearningIntentV1 as Intent;
use crate::intelligence_learning_outbox::IntelligenceLearningOutboxError as OutboxError;
use crate::intelligence_learning_outbox::IntelligenceLearningOutboxRecordV1 as Record;
use crate::intelligence_learning_outbox::IntelligenceLearningOutboxStateV1 as State;
use crate::intelligence_learning_outbox::IntelligenceLearningOutboxV1 as Outbox;

#[path = "intelligence_learning_wire.rs"]
mod wire;

#[path = "intelligence_policy_recording.rs"]
mod policy_recording;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligenceDecisionAppendV1 {
    pub expected_predecessor: Digest32,
    pub run_id: StableId,
    pub run_snapshot_digest: Digest32,
    pub decision_digest: Digest32,
    pub decision: ProductionDecisionV2,
    pub evidence: SignedLearningEvidenceV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligenceOutcomeAppendV1 {
    pub expected_predecessor: Digest32,
    /// The original Decision record, never the Outcome's independently signed ID.
    pub run_id: StableId,
    pub run_snapshot_digest: Digest32,
    pub decision_digest: Digest32,
    pub selected_candidate_id: StableId,
    pub outcome: AuthenticatedOutcomeV1,
    pub evidence: SignedLearningEvidenceV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdIntelligenceLearningDispositionV1 {
    Acknowledged,
    Indeterminate,
    Rejected,
    Revoked,
}

/// Evidence of what happened, never authority for a new operation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdIntelligenceAppendKnowledgeV1 {
    NotAppended,
    PhysicalCommitUnknown,
    LedgerCommittedUnacknowledged(AppendReceipt),
    Acknowledged(AppendReceipt),
    Historical(HistoricalAppendReceiptV1),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligenceLearningReceiptV1 {
    pub intent_id: StableId,
    pub disposition: AgentdIntelligenceLearningDispositionV1,
    pub knowledge: AgentdIntelligenceAppendKnowledgeV1,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct AgentdIntelligenceReconciliationSummaryV1 {
    pub acknowledged: u64,
    pub indeterminate: u64,
    pub rejected: u64,
    pub revoked: u64,
}

#[derive(Debug, thiserror::Error)]
pub enum AgentdIntelligenceLearningErrorV1 {
    #[error("intelligence learning request binding is invalid")]
    Binding,
    #[error("recorded outbox state and verified ledger history disagree")]
    HistoricalStateMismatch,
    #[error("policy Decision recovery needs the full current prepared admission")]
    CurrentPolicyAdmissionRequired {
        intent_id: StableId,
        retained_state: State,
    },
    #[error("intelligence learning encoding failed: {0}")]
    Encoding(#[from] serde_json::Error),
    #[error("intelligence learning outbox failed: {0}")]
    Outbox(#[from] OutboxError),
    #[error("intelligence learning ledger is unavailable: {0}")]
    Ledger(ProductionLedgerError),
    #[error("shared product learning owner is unavailable: {0}")]
    Owner(AgentdIntuitionPolicyError),
    #[error("current owner clock is unavailable: {0}")]
    Clock(crate::AgentdError),
    #[error("intelligence learning outbox mutex is poisoned")]
    Poisoned,
    #[error("learning result is retained but outbox persistence requires recovery: {source}")]
    RecoveryRequired {
        receipt: Box<AgentdIntelligenceLearningReceiptV1>,
        source: OutboxError,
    },
}

type Error = AgentdIntelligenceLearningErrorV1;
type Receipt = AgentdIntelligenceLearningReceiptV1;
type Knowledge = AgentdIntelligenceAppendKnowledgeV1;
type Disposition = AgentdIntelligenceLearningDispositionV1;

pub struct AgentdIntelligenceLearningHostV1 {
    learning: Arc<IntuitionPolicyLearningSink>,
    outbox: Mutex<Outbox>,
}

impl AgentdIntelligenceLearningHostV1 {
    /// Bind the exact existing product sink. No second writer or legacy profile.
    pub fn new(
        policy: &AgentdIntuitionPolicyHostV1,
        learning: Arc<IntuitionPolicyLearningSink>,
        outbox: Outbox,
    ) -> Result<Self, Error> {
        policy
            .require_learning_sink(&learning)
            .map_err(Error::Owner)?;
        Ok(Self {
            learning,
            outbox: Mutex::new(outbox),
        })
    }

    pub fn backlog(&self) -> Result<usize, Error> {
        Ok(self.outbox.lock().map_err(|_| Error::Poisoned)?.backlog())
    }

    #[cfg(test)]
    pub(crate) fn outbox_bytes_for_test(&self) -> Result<Vec<u8>, Error> {
        Ok(self
            .outbox
            .lock()
            .map_err(|_| Error::Poisoned)?
            .bytes_for_test()?)
    }

    pub fn append_decision(
        &self,
        request: AgentdIntelligenceDecisionAppendV1,
    ) -> Result<Receipt, Error> {
        self.append_command(Command::Decision(Box::new(request)), native_clock)
    }

    pub fn append_outcome(
        &self,
        request: AgentdIntelligenceOutcomeAppendV1,
    ) -> Result<Receipt, Error> {
        self.append_command(Command::Outcome(Box::new(request)), native_clock)
    }

    pub(crate) fn append_outcome_with_current(
        &self,
        request: AgentdIntelligenceOutcomeAppendV1,
        clock: impl FnMut() -> Result<u64, Error>,
    ) -> Result<Receipt, Error> {
        self.append_command(Command::Outcome(Box::new(request)), clock)
    }

    pub fn reconcile(&self) -> Result<AgentdIntelligenceReconciliationSummaryV1, Error> {
        self.reconcile_with_clock(native_clock)
    }

    fn append_command(
        &self,
        command: Command,
        mut clock: impl FnMut() -> Result<u64, Error>,
    ) -> Result<Receipt, Error> {
        let intent = command.intent()?;
        let mut outbox = self.outbox.lock().map_err(|_| Error::Poisoned)?;
        self.execute_locked(&mut outbox, intent, &command, &mut clock)
    }

    fn reconcile_with_clock(
        &self,
        mut clock: impl FnMut() -> Result<u64, Error>,
    ) -> Result<AgentdIntelligenceReconciliationSummaryV1, Error> {
        let mut outbox = self.outbox.lock().map_err(|_| Error::Poisoned)?;
        let pending = outbox.reconcileable();
        let mut summary = AgentdIntelligenceReconciliationSummaryV1::default();
        for record in pending {
            let command = Command::decode(&record.intent)?;
            let receipt = self.execute_locked(&mut outbox, record.intent, &command, &mut clock)?;
            match receipt.disposition {
                Disposition::Acknowledged => summary.acknowledged += 1,
                Disposition::Indeterminate => summary.indeterminate += 1,
                Disposition::Rejected => summary.rejected += 1,
                Disposition::Revoked => summary.revoked += 1,
            }
        }
        Ok(summary)
    }

    fn execute_locked(
        &self,
        outbox: &mut Outbox,
        intent: Intent,
        command: &Command,
        clock: &mut impl FnMut() -> Result<u64, Error>,
    ) -> Result<Receipt, Error> {
        // prepare also refuses a fenced outbox before touching the learning owner.
        let record = outbox.prepare(intent)?;
        let resolved = self
            .learning
            .with_writer(|writer| resolve(writer, &record, command, clock))
            .map_err(Error::Owner)??;
        // No shared-writer guard remains while this second file is synchronized.
        if let Err(source) = outbox.transition(
            &record.intent.intent_id,
            record.revision,
            resolved.state,
            resolved.evidence,
        ) {
            return Err(Error::RecoveryRequired {
                receipt: Box::new(resolved.receipt),
                source,
            });
        }
        Ok(resolved.receipt)
    }
}

enum Command {
    Decision(Box<AgentdIntelligenceDecisionAppendV1>),
    Outcome(Box<AgentdIntelligenceOutcomeAppendV1>),
    PolicyDecision {
        request: Box<AgentdIntelligenceDecisionAppendV1>,
        prepared_digest: Digest32,
    },
}

impl Command {
    fn validate(&self) -> Result<(), Error> {
        if matches!(self, Self::PolicyDecision { prepared_digest, .. } if prepared_digest.is_zero())
        {
            return Err(Error::Binding);
        }
        let (snapshot, decision) = match self {
            Self::Decision(request) | Self::PolicyDecision { request, .. } => {
                if request.decision.record_id != request.run_id
                    || request.decision.run_snapshot_digest != request.run_snapshot_digest
                    || request.decision.support_digest != request.decision_digest
                {
                    return Err(Error::Binding);
                }
                (request.run_snapshot_digest, request.decision_digest)
            }
            Self::Outcome(request) => {
                if request.outcome.record_id == request.run_id {
                    return Err(Error::Binding);
                }
                (request.run_snapshot_digest, request.decision_digest)
            }
        };
        if snapshot.is_zero() || decision.is_zero() {
            return Err(Error::Binding);
        }
        // ZERO is only a possible genesis input; the owner compares the real head.
        Ok(())
    }

    fn intent(&self) -> Result<Intent, Error> {
        self.validate()?;
        let payload = serde_json::to_vec(&wire::LearningCommandWireV1::from(self))?;
        let payload_digest = Digest32::of_bytes(&payload);
        let (
            kind,
            run_id,
            expected_predecessor,
            run_snapshot_digest,
            decision_digest,
            selected_candidate_id,
        ) = match self {
            Self::Decision(r) => (
                Kind::Decision,
                &r.run_id,
                r.expected_predecessor,
                r.run_snapshot_digest,
                r.decision_digest,
                &r.decision.selected_candidate_id,
            ),
            Self::PolicyDecision { request: r, .. } => (
                Kind::PolicyDecision,
                &r.run_id,
                r.expected_predecessor,
                r.run_snapshot_digest,
                r.decision_digest,
                &r.decision.selected_candidate_id,
            ),
            Self::Outcome(r) => (
                Kind::Outcome,
                &r.run_id,
                r.expected_predecessor,
                r.run_snapshot_digest,
                r.decision_digest,
                &r.selected_candidate_id,
            ),
        };
        let intent = Intent {
            intent_id: intent_id(kind, payload_digest)?,
            run_id: run_id.clone(),
            kind,
            expected_predecessor,
            run_snapshot_digest,
            decision_digest,
            selected_candidate_id: selected_candidate_id.clone(),
            payload_digest,
            payload,
        };
        intent.validate()?;
        Ok(intent)
    }

    fn decode(intent: &Intent) -> Result<Self, Error> {
        intent.validate()?;
        let command: Self =
            serde_json::from_slice::<wire::LearningCommandWireV1>(&intent.payload)?.try_into()?;
        command.validate()?;
        let expected = command.intent()?;
        // The signed fields and every relationship must agree. Preserve original
        // payload bytes; this comparison does not rewrite or re-sign them.
        if intent.intent_id != intent_id(intent.kind, intent.payload_digest)?
            || intent.kind != expected.kind
            || intent.run_id != expected.run_id
            || intent.expected_predecessor != expected.expected_predecessor
            || intent.run_snapshot_digest != expected.run_snapshot_digest
            || intent.decision_digest != expected.decision_digest
            || intent.selected_candidate_id != expected.selected_candidate_id
        {
            return Err(Error::Binding);
        }
        Ok(command)
    }

    fn historical(
        &self,
        writer: &LedgerWriter,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        match self {
            Self::Decision(r) | Self::PolicyDecision { request: r, .. } => {
                writer.historical_decision_receipt(r.expected_predecessor, &r.decision, &r.evidence)
            }
            Self::Outcome(r) => {
                let receipt = writer.historical_outcome_receipt(
                    r.expected_predecessor,
                    &r.outcome,
                    &r.evidence,
                )?;
                if receipt.is_some() {
                    writer.verify_recorded_intelligence_decision_binding(
                        &r.run_id,
                        &r.outcome.episode_id,
                        r.run_snapshot_digest,
                        &r.selected_candidate_id,
                        r.decision_digest,
                    )?;
                }
                Ok(receipt)
            }
        }
    }

    fn append(
        &self,
        writer: &mut LedgerWriter,
        now: u64,
    ) -> Result<AppendReceipt, ProductionLedgerError> {
        match self {
            // A policy row is observation-only without its full current callback.
            Self::PolicyDecision { .. } => {
                Err(ProductionLedgerError::AuthenticatedDecisionRequired)
            }
            Self::Decision(r) => {
                writer.append_decision(r.expected_predecessor, r.decision.clone(), &r.evidence, now)
            }
            Self::Outcome(r) => {
                writer.verify_active_intelligence_decision_binding(
                    &r.run_id,
                    &r.outcome.episode_id,
                    r.run_snapshot_digest,
                    &r.selected_candidate_id,
                    r.decision_digest,
                )?;
                writer.append_outcome(r.expected_predecessor, r.outcome.clone(), &r.evidence, now)
            }
        }
    }
}

struct Resolved {
    receipt: Receipt,
    state: State,
    evidence: Digest32,
}

fn resolve(
    writer: &mut LedgerWriter,
    record: &Record,
    command: &Command,
    clock: &mut impl FnMut() -> Result<u64, Error>,
) -> Result<Resolved, Error> {
    // A poisoned/unavailable owner or conflicting history stops before any append
    // and leaves Prepared/Indeterminate/known-commit state untouched.
    let history = command.historical(writer).map_err(Error::Ledger)?;
    if matches!(
        record.state,
        State::Acknowledged | State::CommittedUnacknowledged
    ) && history
        .as_ref()
        .is_none_or(|h| Some(h.append.chain_digest) != record.terminal_evidence_digest)
    {
        return Err(Error::HistoricalStateMismatch);
    }
    match record.state {
        State::Acknowledged => {
            let h = history.ok_or(Error::HistoricalStateMismatch)?;
            if h.state != HistoricalAppendStateV1::WitnessAcknowledged {
                return Err(Error::HistoricalStateMismatch);
            }
            return Ok(from_history(&record.intent.intent_id, h));
        }
        State::Rejected | State::Revoked => {
            if history.is_some() {
                return Err(Error::HistoricalStateMismatch);
            }
            return Ok(Resolved {
                receipt: Receipt {
                    intent_id: record.intent.intent_id.clone(),
                    disposition: if record.state == State::Rejected {
                        Disposition::Rejected
                    } else {
                        Disposition::Revoked
                    },
                    knowledge: Knowledge::NotAppended,
                },
                state: record.state,
                evidence: record
                    .terminal_evidence_digest
                    .ok_or(Error::HistoricalStateMismatch)?,
            });
        }
        State::Prepared | State::Indeterminate | State::CommittedUnacknowledged => {}
    }
    if let Some(h) = history.as_ref()
        && h.state == HistoricalAppendStateV1::WitnessAcknowledged
    {
        return Ok(from_history(&record.intent.intent_id, h.clone()));
    }
    if matches!(command, Command::PolicyDecision { .. }) {
        return history
            .map(|h| from_history(&record.intent.intent_id, h))
            .ok_or_else(|| Error::CurrentPolicyAdmissionRequired {
                intent_id: record.intent.intent_id.clone(),
                retained_state: record.state,
            });
    }
    let now = match clock() {
        Ok(now) => now,
        Err(error) => {
            return history
                .map(|h| from_history(&record.intent.intent_id, h))
                .ok_or(error);
        }
    };
    let resolved = classify_append(
        &record.intent.intent_id,
        history,
        command.append(writer, now),
    )?;
    if record.state == State::Indeterminate
        && matches!(resolved.state, State::Rejected | State::Revoked)
    {
        // A later admission refusal cannot erase a previously unknown physical
        // append. Missing history is not evidence that this old operation failed.
        // Preserve its original uncertainty until exact replay proves the result.
        return Ok(Resolved {
            receipt: Receipt {
                intent_id: record.intent.intent_id.clone(),
                disposition: Disposition::Indeterminate,
                knowledge: Knowledge::PhysicalCommitUnknown,
            },
            state: State::Indeterminate,
            evidence: record
                .terminal_evidence_digest
                .ok_or(Error::HistoricalStateMismatch)?,
        });
    }
    Ok(resolved)
}

fn classify_append(
    intent_id: &StableId,
    historical: Option<HistoricalAppendReceiptV1>,
    result: Result<AppendReceipt, ProductionLedgerError>,
) -> Result<Resolved, Error> {
    let (state, knowledge, evidence) = match result {
        Ok(receipt) => {
            let evidence = receipt.chain_digest;
            (
                State::Acknowledged,
                Knowledge::Acknowledged(receipt),
                evidence,
            )
        }
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => {
            let evidence = receipt.chain_digest;
            (
                State::CommittedUnacknowledged,
                Knowledge::LedgerCommittedUnacknowledged(receipt),
                evidence,
            )
        }
        Err(
            error @ (ProductionLedgerError::Ledger(
                LedgerError::InternalInvariant
                | LedgerError::RecordLimitExceeded
                | LedgerError::SequenceOverflow
                | LedgerError::Arithmetic
                | LedgerError::SnapshotHeadMismatch
                | LedgerError::SnapshotRecordMismatch(_),
            )
            | ProductionLedgerError::Durable(DurableLedgerError::Semantic(
                LedgerError::InternalInvariant
                | LedgerError::RecordLimitExceeded
                | LedgerError::SequenceOverflow
                | LedgerError::Arithmetic
                | LedgerError::SnapshotHeadMismatch
                | LedgerError::SnapshotRecordMismatch(_),
            ))),
        ) => {
            // Pre-write does not mean request rejection: owner/index corruption
            // and operational limits must leave the existing outbox row intact.
            return Err(Error::Ledger(error));
        }
        Err(_) if historical.is_some() => {
            return Ok(from_history(
                intent_id,
                historical.ok_or(Error::HistoricalStateMismatch)?,
            ));
        }
        Err(error) => {
            let evidence = error_digest(&error);
            match &error {
                ProductionLedgerError::Evidence(_)
                | ProductionLedgerError::Binding(_)
                | ProductionLedgerError::Role(_)
                | ProductionLedgerError::AuthenticatedDecisionRequired
                | ProductionLedgerError::OutcomeWatermarkRequired
                | ProductionLedgerError::Ledger(_)
                | ProductionLedgerError::Durable(
                    DurableLedgerError::Conflict | DurableLedgerError::Semantic(_),
                ) => {
                    let state = if is_revocation(&error) {
                        State::Revoked
                    } else {
                        State::Rejected
                    };
                    (state, Knowledge::NotAppended, evidence)
                }
                ProductionLedgerError::Durable(DurableLedgerError::Capacity)
                | ProductionLedgerError::UnsupportedBackend
                | ProductionLedgerError::Causal(_)
                | ProductionLedgerError::Dataset(_) => return Err(Error::Ledger(error)),
                ProductionLedgerError::Durable(_)
                | ProductionLedgerError::WitnessLag
                | ProductionLedgerError::IndeterminateAfterTopologyChange { .. }
                | ProductionLedgerError::IndeterminateAfterLedgerCommit { .. } => (
                    State::Indeterminate,
                    Knowledge::PhysicalCommitUnknown,
                    evidence,
                ),
            }
        }
    };
    let disposition = match state {
        State::Acknowledged => Disposition::Acknowledged,
        State::Indeterminate | State::CommittedUnacknowledged => Disposition::Indeterminate,
        State::Rejected => Disposition::Rejected,
        State::Revoked => Disposition::Revoked,
        State::Prepared => return Err(Error::Binding),
    };
    Ok(Resolved {
        receipt: Receipt {
            intent_id: intent_id.clone(),
            disposition,
            knowledge,
        },
        state,
        evidence,
    })
}

fn from_history(intent_id: &StableId, history: HistoricalAppendReceiptV1) -> Resolved {
    let (state, disposition) = match history.state {
        HistoricalAppendStateV1::WitnessAcknowledged => {
            (State::Acknowledged, Disposition::Acknowledged)
        }
        HistoricalAppendStateV1::LedgerCommittedUnacknowledged => {
            (State::CommittedUnacknowledged, Disposition::Indeterminate)
        }
    };
    Resolved {
        evidence: history.append.chain_digest,
        state,
        receipt: Receipt {
            intent_id: intent_id.clone(),
            disposition,
            knowledge: Knowledge::Historical(history),
        },
    }
}

fn intent_id(kind: Kind, payload: Digest32) -> Result<StableId, Error> {
    let kind = match kind {
        Kind::Decision => "decision",
        Kind::Outcome => "outcome",
        Kind::PolicyDecision => "policy-decision",
    };
    StableId::new(format!("intelligence-learning:{kind}:{payload}")).map_err(|_| Error::Binding)
}

fn native_clock() -> Result<u64, Error> {
    crate::authbus_ingress::now_ms().map_err(Error::Clock)
}

fn is_revocation(error: &ProductionLedgerError) -> bool {
    matches!(
        error,
        ProductionLedgerError::Evidence(SignedEvidenceError::Revoked)
    )
}

fn error_digest(error: &ProductionLedgerError) -> Digest32 {
    Digest32::of_bytes(format!("hepta.agentd.intelligence-learning-error.v1:{error:?}").as_bytes())
}

#[cfg(test)]
#[path = "intelligence_learning_host_tests.rs"]
mod tests;
