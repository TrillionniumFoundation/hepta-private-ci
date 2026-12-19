//! As-of current terminal usefulness read from the existing owners.
//!
//! Historical ACKs are retained facts. They are not current source permission.
//! This read neither signs nor appends, and grants no training or FinalUse.

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AuthenticatedOutcomeRecordV2;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_learning_ledger::validate_authenticated_outcome;
use codex_hepta_learning_ledger::verify_signed_independent_roles_v1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use tokio_util::sync::CancellationToken;

use super::Error;
use super::NativeTerminalCaptureAttemptV1;
use super::NativeTerminalCaptureBindingV1;
use super::NativeTerminalDecisionV1;
use super::SharedTerminalRuntimeOwnerV1;
use super::bind_current_source;
use super::native_terminal_capture_payload_v1;
use super::native_terminal_outcome_relation_payload_v1;
use super::require_original_decision;
use crate::AgentdState;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Original signed materials and the ledger pin retained by the capture owner.
/// Public claims are not authority; every field is checked by the live owner.
#[derive(Clone, Debug)]
pub struct NativeCurrentTerminalRequestV1 {
    pub policy_id: Sha256Digest,
    pub decision: NativeTerminalDecisionV1,
    pub attempt: NativeTerminalCaptureAttemptV1,
    pub expected_ledger_binding: Digest32,
}

impl NativeCurrentTerminalRequestV1 {
    pub(crate) fn validate_bounds(&self) -> Result<(), Error> {
        native_terminal_capture_payload_v1(&self.attempt.binding)?;
        if self.decision.decision.candidate_ids.len() > 128
            || self.expected_ledger_binding.is_zero()
        {
            return Err(Error::Binding("current native request bounds/ledger pin"));
        }
        Ok(())
    }
}

/// Privately constructed, non-serializable observation at `checked_at_ms`.
/// Future use requires another owner read. Sequential owner checks do not
/// constitute a cross-store transaction or a durable Segment/learning grant.
#[derive(Clone, Debug)]
pub struct NativeCurrentTerminalObservationV1 {
    binding: NativeTerminalCaptureBindingV1,
    outcome: AuthenticatedOutcomeRecordV2,
    historical: HistoricalAppendReceiptV1,
    checked_at_ms: u64,
}

impl NativeCurrentTerminalObservationV1 {
    pub fn binding(&self) -> &NativeTerminalCaptureBindingV1 {
        &self.binding
    }
    pub fn outcome(&self) -> &AuthenticatedOutcomeRecordV2 {
        &self.outcome
    }
    pub fn historical_receipt(&self) -> &HistoricalAppendReceiptV1 {
        &self.historical
    }
    pub fn ledger_binding_digest(&self) -> Digest32 {
        self.historical.ledger_binding_digest
    }
    pub fn outcome_event_digest(&self) -> Digest32 {
        self.historical.append.event_digest
    }
    pub fn checked_at_ms(&self) -> u64 {
        self.checked_at_ms
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(crate) async fn observe_current_native_terminal(
        &self,
        request: NativeCurrentTerminalRequestV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<NativeCurrentTerminalObservationV1, Error> {
        request.validate_bounds()?;
        Self::require_admission(state, cancellation)?;
        let source = self.replay.read_source(&request.policy_id).await?;
        self.learning.with_writer(|writer| {
            Self::require_admission(state, cancellation)?;
            let observation = &request.attempt.binding.observation;
            let (event, ledger_binding) =
                require_original_decision(writer, observation, &request.decision)?;
            let intent = &request.attempt.intent;
            let historical = writer
                .historical_outcome_receipt(intent.predecessor, &intent.outcome, &intent.evidence)?
                .ok_or(Error::Binding("current native original Outcome missing"))?;
            if historical.state != HistoricalAppendStateV1::WitnessAcknowledged
                || ledger_binding != request.expected_ledger_binding
                || historical.ledger_binding_digest != request.expected_ledger_binding
            {
                return Err(Error::Binding("current native acknowledged ledger owner"));
            }
            let record = writer.read_active_authenticated_outcome(
                &intent.outcome.record_id,
                &observation.run_id,
            )?;
            if record.event_digest != historical.append.event_digest {
                return Err(Error::Binding("current native exact Outcome event"));
            }
            let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &record.event else {
                return Err(Error::Binding("current native authenticated Outcome"));
            };
            let run = state.native_terminal_capture_run(observation)?;
            let binding =
                bind_current_source(&source, observation.clone(), &request.decision, event, run)?;
            if binding != request.attempt.binding {
                return Err(Error::Binding("current native source/run changed"));
            }
            // All source I/O, owner wait, witness and run reads precede this
            // actual clock. Original execution deadlines are binding facts,
            // not a new expiry for a legitimately delayed terminal label.
            let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
            validate_current_sources_at(&source, &request, writer.verifier(), now)?;
            Ok(NativeCurrentTerminalObservationV1 {
                binding,
                outcome: outcome.clone(),
                historical,
                checked_at_ms: now,
            })
        })?
    }
}

/// Pure final-window validation; callers cannot inject the production clock.
fn validate_current_sources_at(
    source: &SharedExperienceUseV1,
    request: &NativeCurrentTerminalRequestV1,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<(), Error> {
    let seconds =
        i64::try_from(now / 1_000).map_err(|_| Error::Binding("current native Unix seconds"))?;
    source
        .revalidate_time_window(seconds)
        .map_err(crate::SharedTerminalCellError::from)?;
    let generator = verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            &request.decision.evidence,
            &decision_signing_payload_v2(&request.decision.decision)?,
            now,
        )
        .map_err(ProductionLedgerError::from)?;
    let intent = &request.attempt.intent;
    let observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &intent.evidence,
            &outcome_signing_payload_v2(&intent.outcome),
            now,
        )
        .map_err(ProductionLedgerError::from)?;
    let relation = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &request.attempt.relation_evidence,
            &native_terminal_outcome_relation_payload_v1(
                &request.attempt.binding,
                &intent.outcome,
            )?,
            now,
        )
        .map_err(ProductionLedgerError::from)?;
    if observer.principal() != &intent.outcome.observer
        || observer.principal() != relation.principal()
        || observer.controller_id() != relation.controller_id()
    {
        return Err(Error::Binding("current native original Observer identity"));
    }
    verify_signed_independent_roles_v1(&generator, &observer, now)
        .map_err(ProductionLedgerError::from)?;
    if intent.outcome.watermark.terminality != OutcomeTerminalityV1::Terminal {
        return Err(Error::Binding(
            "current native terminal usefulness unavailable",
        ));
    }
    // Retain the existing units, delay/watermark and terminal completeness rules.
    validate_authenticated_outcome(generator.principal(), &intent.outcome, now)
        .map_err(ProductionLedgerError::from)?;
    Ok(())
}

#[cfg(test)]
#[path = "native_terminal_current_tests.rs"]
mod tests;
