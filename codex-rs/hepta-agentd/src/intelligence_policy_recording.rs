//! Policy-specific exact recording: no replay from a digest in place of proof.
use super::*;
use crate::AgentdIntuitionPolicyError as PolicyError;

impl AgentdIntelligenceLearningHostV1 {
    pub(crate) fn record_policy_decision(
        &self,
        request: AgentdIntelligenceDecisionAppendV1,
        prepared_digest: Digest32,
        current_admission: impl FnOnce() -> Result<u64, PolicyError>,
        commit: impl FnOnce(&mut LedgerWriter, u64) -> Result<AppendReceipt, PolicyError>,
    ) -> Result<AppendReceipt, PolicyError> {
        let command = Command::PolicyDecision {
            request: Box::new(request),
            prepared_digest,
        };
        let intent = command.intent().map_err(recording_error)?;
        let mut outbox = self
            .outbox
            .lock()
            .map_err(|_| recording_error(Error::Poisoned))?;
        // This write has no learning effect. A rejected current proof leaves the
        // prepared row available for a later, fully authorized exact attempt.
        let record = outbox
            .prepare(intent)
            .map_err(|error| recording_error(error.into()))?;
        let resolution = self.learning.with_writer(|writer| {
            resolve_policy(writer, &record, &command, current_admission, commit)
        })??;
        // The sole writer has been released; only the outbox lock remains.
        if let Some(retained) = resolution.retained
            && let Err(source) = outbox.transition(
                &record.intent.intent_id,
                record.revision,
                retained.state,
                retained.evidence,
            )
        {
            return Err(PolicyError::RecordingRecoveryRequired {
                receipt: Box::new(retained.receipt),
                source,
                admission: resolution.result.err().map(Box::new),
            });
        }
        resolution.result
    }

    /// Observe pending Decision and Outcome facts on the one shared outbox.
    /// The callback always refuses new appends; only exact retained history can
    /// advance an outbox observation. Missing history remains an error.
    pub(crate) fn observe_recorded_history(
        &self,
    ) -> Result<AgentdIntelligenceReconciliationSummaryV1, Error> {
        let mut outbox = self.outbox.lock().map_err(|_| Error::Poisoned)?;
        let pending = outbox.reconcileable();
        let mut summary = AgentdIntelligenceReconciliationSummaryV1::default();
        for record in pending {
            let command = Command::decode(&record.intent)?;
            let receipt = self.execute_locked(&mut outbox, record.intent, &command, &mut || {
                Err(Error::Binding)
            })?;
            match receipt.disposition {
                Disposition::Acknowledged => summary.acknowledged += 1,
                Disposition::Indeterminate => summary.indeterminate += 1,
                Disposition::Rejected | Disposition::Revoked => return Err(Error::Binding),
            }
        }
        Ok(summary)
    }
}

struct PolicyResolution {
    result: Result<AppendReceipt, PolicyError>,
    retained: Option<Resolved>,
}

fn resolve_policy(
    writer: &mut LedgerWriter,
    record: &Record,
    command: &Command,
    current_admission: impl FnOnce() -> Result<u64, PolicyError>,
    commit: impl FnOnce(&mut LedgerWriter, u64) -> Result<AppendReceipt, PolicyError>,
) -> Result<PolicyResolution, PolicyError> {
    let history = command
        .historical(writer)
        .map_err(|error| recording_error(Error::Ledger(error)))?;
    // Current admission never rewrites an acknowledged or known committed fact.
    if matches!(
        record.state,
        State::Acknowledged | State::CommittedUnacknowledged
    ) && history.as_ref().is_none_or(|value| {
        Some(value.append.chain_digest) != record.terminal_evidence_digest
            || (record.state == State::Acknowledged
                && value.state != HistoricalAppendStateV1::WitnessAcknowledged)
    }) {
        return Err(recording_error(Error::HistoricalStateMismatch));
    }
    if matches!(record.state, State::Rejected | State::Revoked) {
        return Err(recording_error(Error::HistoricalStateMismatch));
    }
    // Historical presence is not authority: every attempted append still runs
    // the caller's full current RunStart and prepared proof under this writer.
    let result = current_admission().and_then(|now| commit(writer, now));
    match result {
        Ok(receipt) => {
            let retained = classify_append(&record.intent.intent_id, history, Ok(receipt.clone()))
                .map_err(recording_error)?;
            Ok(PolicyResolution {
                result: Ok(receipt),
                retained: Some(retained),
            })
        }
        Err(error) => {
            let retained = retain_policy_failure(record, history, &error)?;
            let error = match &retained {
                Some(retained) => PolicyError::AdmissionWithRetainedLearning {
                    intent_id: record.intent.intent_id.clone(),
                    knowledge: Box::new(retained.receipt.knowledge.clone()),
                    source: Box::new(error),
                },
                None => error,
            };
            Ok(PolicyResolution {
                result: Err(error),
                retained,
            })
        }
    }
}

fn retain_policy_failure(
    record: &Record,
    history: Option<HistoricalAppendReceiptV1>,
    error: &PolicyError,
) -> Result<Option<Resolved>, PolicyError> {
    if let Some(history) = history {
        return Ok(Some(from_history(&record.intent.intent_id, history)));
    }
    let (state, knowledge, evidence) = match error {
        PolicyError::IndeterminateAfterLedgerCommit { receipt } => (
            State::CommittedUnacknowledged,
            Knowledge::LedgerCommittedUnacknowledged(receipt.clone()),
            receipt.chain_digest,
        ),
        _ if record.state == State::Indeterminate => (
            State::Indeterminate,
            Knowledge::PhysicalCommitUnknown,
            record
                .terminal_evidence_digest
                .ok_or_else(|| recording_error(Error::HistoricalStateMismatch))?,
        ),
        PolicyError::Learning(error) if physical_commit_unknown(error) => (
            State::Indeterminate,
            Knowledge::PhysicalCommitUnknown,
            error_digest(error),
        ),
        // A proof/admission/capacity/invariant failure does not permanently
        // reject a prepared intent, and cannot erase an older uncertain result.
        _ => return Ok(None),
    };
    Ok(Some(Resolved {
        receipt: Receipt {
            intent_id: record.intent.intent_id.clone(),
            disposition: Disposition::Indeterminate,
            knowledge,
        },
        state,
        evidence,
    }))
}

fn physical_commit_unknown(error: &ProductionLedgerError) -> bool {
    match error {
        ProductionLedgerError::Durable(
            DurableLedgerError::Conflict
            | DurableLedgerError::Semantic(_)
            | DurableLedgerError::Capacity,
        ) => false,
        ProductionLedgerError::Durable(_)
        | ProductionLedgerError::WitnessLag
        | ProductionLedgerError::IndeterminateAfterTopologyChange { .. } => true,
        _ => false,
    }
}

fn recording_error(error: Error) -> PolicyError {
    PolicyError::LearningRecording(Box::new(error))
}
