//! Read-only source checks for the live learning lane. The witness confirms
//! history. Observer verification and live run checks establish the current
//! relation. Neither grants final use, model selection or publication.
use std::time::SystemTime;

use codex_hepta_learning_artifacts::LearningIterationError;
use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Observation;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;

use super::Capture;
use super::Error;
use super::Owner;
use crate::AgentdState;
use crate::NativeTerminalBoundaryV1;
use crate::NativeTerminalPhysicalStatusV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::native_terminal_outcome_relation_payload_v1;

const MISMATCH: Error = Error::Rejected(LearningIterationError::ContextMismatch);

pub(super) async fn history(
    terminal: &SharedTerminalRuntimeHandleV1,
    capture: &Capture,
) -> Result<(), Error> {
    let intent = &capture.intent;
    let result = terminal
        .call(Request::HistoricalOutcome {
            predecessor: intent.predecessor,
            outcome: Box::new(intent.outcome.clone()),
            evidence: Box::new(intent.evidence.clone()),
        })
        .await
        .map_err(|_| Error::Unavailable)?;
    let Reply::HistoricalAppend(Some(record)) = result else {
        return Err(MISMATCH);
    };
    // An idempotent historical read may differ in append disposition.
    if record.state != HistoricalAppendStateV1::WitnessAcknowledged
        || record.append.event_digest != capture.append.event_digest
        || record.append.sequence != capture.append.sequence
        || record.append.chain_digest != capture.append.chain_digest
    {
        return Err(MISMATCH);
    }
    Ok(())
}

pub(super) fn validate(
    owner: &Owner,
    capture: &Capture,
    state: &AgentdState,
    verifier: &LearningEvidenceVerifierV1,
) -> Result<(), Error> {
    let snapshot = owner.snapshot()?;
    let request = &snapshot.request;
    let binding = &capture.binding;
    let observation = &binding.observation;
    let outcome = &capture.intent.outcome;
    if observation.physical_status != NativeTerminalPhysicalStatusV1::Completed
        || observation.boundary != NativeTerminalBoundaryV1::Succeeded
        || outcome.watermark.terminality != OutcomeTerminalityV1::Terminal
        || outcome.value.is_none()
        || outcome.observed_at.is_none()
        || request.completed_task_receipt != capture.append.event_digest
        || request.envelope.objective_digest != verifier.objective_digest()
        || snapshot.owners.evidence_trust_digest != verifier.trust_digest()
        || request.agent_id.as_str() != observation.agent_id.as_str()
        || request.source_run_id != observation.run_id
        || outcome.episode_id != observation.run_id
        || outcome.support_digest != binding.outcome_support_digest().map_err(|_| MISMATCH)?
        || state
            .native_terminal_capture_run(observation)
            .map_err(|_| MISMATCH)?
            != binding.run
    {
        return Err(MISMATCH);
    }
    let relation =
        native_terminal_outcome_relation_payload_v1(binding, outcome).map_err(|_| MISMATCH)?;
    let now = SystemTime::now()
        .duration_since(SystemTime::UNIX_EPOCH)
        .map_err(|_| Error::Unavailable)?
        .as_millis()
        .try_into()
        .map_err(|_| Error::Unavailable)?;
    let observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &capture.intent.evidence,
            &outcome_signing_payload_v2(outcome),
            now,
        )
        .map_err(|_| MISMATCH)?;
    let linked = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &capture.relation_evidence,
            &relation,
            now,
        )
        .map_err(|_| MISMATCH)?;
    if observer.principal() != linked.principal()
        || observer.controller_id() != linked.controller_id()
    {
        return Err(MISMATCH);
    }
    Ok(())
}

/// This profile uses the selected head payload as the new content pin.
/// Previous journals must remain under the host's independent retention.
pub(super) fn successor(previous: &Owner, parent: Digest32, next: &Owner) -> Result<(), Error> {
    let old = previous.snapshot()?;
    let new = next.snapshot()?;
    let selected = previous.selected()?.ok_or(MISMATCH)?;
    let request = &new.request;
    let (run, task, pin) = match old.receipts.last().map(|r| &r.observation) {
        Some(Observation::NextUse {
            state_partition,
            committed_step_receipt,
            ..
        }) => (
            &state_partition.run_id,
            *committed_step_receipt,
            selected.components.heads,
        ),
        Some(Observation::RetainedModelNextUse {
            state_partition,
            committed_step_receipt,
            ..
        }) => (
            &state_partition.run_id,
            *committed_step_receipt,
            old.request.selected_artifact_digest,
        ),
        _ => return Err(MISMATCH),
    };
    if old.head_digest != parent
        || request.operation_id.as_str() != format!("terminal.next.{parent}")
        || request.operation_id == old.request.operation_id
        || !new.receipts.is_empty()
        || !next.needs_first_dispatch()?
        || request.principal_id != old.request.principal_id
        || request.agent_id != old.request.agent_id
        || request.cell_id != old.request.cell_id
        || request.evaluation_profile != old.request.evaluation_profile
        || request.envelope.objective_digest != old.request.envelope.objective_digest
        || new.owners != old.owners
        || &request.source_run_id != run
        || request.completed_task_receipt != task
        || request.selected_artifact_digest != pin
        || &request.selected_bundle != selected
    {
        return Err(MISMATCH);
    }
    Ok(())
}
