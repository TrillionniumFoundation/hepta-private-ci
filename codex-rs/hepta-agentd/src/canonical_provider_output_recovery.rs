//! Same Prompt writer persists verified intent before the original Ledger CAS.
//! Cold reads never reissue Core or turn Indeterminate into Objective success.
use codex_hepta_codex_adapter::PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;

use super::*;
use crate::CanonicalProviderOutputAppendIntentV1;
use crate::CanonicalProviderOutputCaptureAttemptV1;
use crate::prompt_runtime::StoredCanonicalLearningIntent;
use crate::state::RecoveredCanonicalProviderOutputV1;

pub(super) fn prompt_error(error: crate::AgentdPromptRuntimeError) -> Error {
    Error::Agentd(crate::AgentdError::Protocol(format!(
        "canonical learning journal: {error}"
    )))
}

pub(super) fn admit_prepared(
    prepared: &PreparedCanonicalProviderOutputCaptureV1,
    signed: &SignedCanonicalProviderOutputOutcomeV1,
    state: &AgentdState,
    cancellation: &CancellationToken,
    source: &SharedExperienceUseV1,
    writer: &LedgerWriter,
) -> Result<u64, Error> {
    SharedTerminalRuntimeOwnerV1::require_admission(state, cancellation)?;
    let observed_now = prepared.observed.require_current_without_io(state)?;
    let (event, ledger_binding) =
        require_original_decision(writer, prepared.observed.facts(), &prepared.decision)?;
    if ledger_binding != prepared.ledger_binding_digest {
        return Err(Error::Binding("canonical capture original Ledger changed"));
    }
    let current = bind_current_source(
        source,
        prepared.observed.facts().clone(),
        &prepared.decision,
        event,
    )?;
    if current != prepared.binding {
        return Err(Error::Binding("canonical capture original source changed"));
    }
    let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
    if now < observed_now || now >= current.output.deadline_unix_ms {
        return Err(Error::Binding("canonical capture commit clock"));
    }
    verify::verify_observer_pair(writer, &current, signed, now)?;
    Ok(now)
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(in super::super) async fn persist_canonical_provider_output(
        &self,
        prepared: PreparedCanonicalProviderOutputCaptureV1,
        signed: SignedCanonicalProviderOutputOutcomeV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<PreparedCanonicalProviderOutputCaptureV1, Error> {
        if !Arc::ptr_eq(&prepared.owner, &self.identity) {
            return Err(Error::Binding("canonical capture runtime owner"));
        }
        let source = self.replay.read_source(&prepared.policy_id).await?;
        prepared.observed.require_current(state).await?;
        self.learning.with_writer(|writer| -> Result<(), Error> {
            let now = admit_prepared(&prepared, &signed, state, cancellation, &source, writer)?;
            let intent = StoredCanonicalLearningIntent::from_verified(
                &prepared.binding,
                &prepared.decision,
                prepared.predecessor,
                prepared.ledger_binding_digest,
                &signed,
                now,
            )
            .map_err(prompt_error)?;
            state
                .prompt_pipeline_owner()
                .runtime_owner()
                .persist_canonical_learning_intent(intent)
                .map_err(prompt_error)?;
            // Fsync cannot extend validity. Recheck NOW without an append.
            admit_prepared(&prepared, &signed, state, cancellation, &source, writer)?;
            Ok(())
        })??;
        prepared.observed.require_current(state).await?;
        let after = self.replay.read_source(&prepared.policy_id).await?;
        if bind_current_source(
            &after,
            prepared.observed.facts().clone(),
            &prepared.decision,
            prepared.binding.decision_event_digest,
        )? != prepared.binding
        {
            return Err(Error::Binding("source changed after intent persistence"));
        }
        Ok(prepared)
    }

    pub(in super::super) async fn reconcile_canonical_provider_output(
        &self,
        run_id: StableId,
        host_attempt_id: String,
        state: &AgentdState,
    ) -> Result<CanonicalProviderOutputRecoveryV1, Error> {
        let Some(history) = state
            .observe_canonical_output_history(&run_id, &host_attempt_id)
            .await?
        else {
            return Ok(CanonicalProviderOutputRecoveryV1::MissingIntent {
                run_id,
                host_attempt_id,
            });
        };
        let result = self.learning.with_writer(|writer| -> Result<_, Error> {
            history.require_original_without_io(state)?;
            let retained = history.intent();
            let attempt = capture_attempt(&history)?;
            if let Some(receipt) = historical_append(writer, &history)? {
                Ok(CanonicalProviderOutputRecoveryV1::Historical {
                    attempt: Box::new(attempt),
                    receipt: Box::new(receipt),
                })
            } else {
                // Historical authentication uses the original verification
                // clock only. This branch never authorizes a new CAS.
                verify::verify_observer_pair(
                    writer,
                    history.binding(),
                    &retained.signed_outcome().map_err(prompt_error)?,
                    retained.verified_unix_ms(),
                )?;
                Ok(CanonicalProviderOutputRecoveryV1::Pending(Box::new(
                    CanonicalProviderOutputPendingIntentV1 {
                        attempt,
                        ledger_binding_digest: retained.ledger_binding_digest(),
                        originally_verified_unix_ms: retained.verified_unix_ms(),
                    },
                )))
            }
        })??;
        history.require_original(state).await?;
        Ok(result)
    }

    pub(in super::super) async fn resume_canonical_provider_output(
        &self,
        run_id: StableId,
        host_attempt_id: String,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<AppendReceipt, Error> {
        let history = state
            .observe_canonical_output_history(&run_id, &host_attempt_id)
            .await?
            .ok_or(Error::Binding(
                "missing durable signed intent: recovery remains incomplete",
            ))?;
        // Resume still passes the actor's ordinary readiness/cancellation gate.
        // Once admitted, an existing append is read without a new CAS or a
        // renewal of its old signatures. Reconcile is the separate history API.
        let existing = self
            .learning
            .with_writer(|writer| historical_append(writer, &history))??;
        if let Some(existing) = existing {
            history.require_original(state).await?;
            return acknowledged_history(existing);
        }
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
            return Err(Error::Binding(
                "Phase A retains pending history without a new producer",
            ));
        }
        Self::require_admission(state, cancellation)?;
        history.require_current(state).await?;
        let retained = history.intent();
        let policy = retained.policy_id().map_err(prompt_error)?;
        let source = self.replay.read_source(&policy).await?;
        history.require_current(state).await?;
        let signed = retained.signed_outcome().map_err(prompt_error)?;
        let decision = retained.original_decision().map_err(prompt_error)?;
        let append = self.learning.with_writer(|writer| -> Result<_, Error> {
            // The actor is the sole writer. Still inspect an intervening exact
            // commit before considering any new CAS.
            if let Some(existing) = historical_append(writer, &history)? {
                return acknowledged_history(existing);
            }
            Self::require_admission(state, cancellation)?;
            let checked_now = history.require_current_without_io(state)?;
            let (event, ledger_binding) =
                require_original_decision(writer, &history.binding().output, &decision)?;
            if ledger_binding != retained.ledger_binding_digest()
                || bind_current_source(&source, history.binding().output.clone(), &decision, event)?
                    != *history.binding()
                || writer.snapshot()?.head_digest != retained.predecessor()
            {
                return Err(Error::Binding(
                    "pending intent source/Ledger predecessor changed",
                ));
            }
            verify::verify_observer_pair(
                writer,
                history.binding(),
                &signed,
                retained.verified_unix_ms(),
            )?;
            let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
            if now < checked_now
                || now < retained.verified_unix_ms()
                || now >= retained.deadline_unix_ms()
            {
                return Err(Error::Binding(
                    "pending intent current clock expired/reversed",
                ));
            }
            // History never substitutes for current key/authority/grant,
            // cancellation, deadline and original writer admission.
            verify::verify_observer_pair(writer, history.binding(), &signed, now)?;
            Self::require_admission(state, cancellation)?;
            history.require_current_without_io(state)?;
            Ok(writer.append_outcome(
                retained.predecessor(),
                signed.outcome.clone(),
                &signed.outcome_evidence,
                now,
            )?)
        })??;
        if state
            .prompt_pipeline_owner()
            .runtime_owner()
            .acknowledge_canonical_learning_intent(retained, &append)
            .is_err()
        {
            return Err(Error::AdmissionChanged {
                recovery: Some(Box::new(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append),
                )),
            });
        }
        let current_output = history.require_current(state).await;
        let current_source = self.replay.read_source(&policy).await;
        let source_equal = current_source
            .as_ref()
            .ok()
            .and_then(|source| {
                bind_current_source(
                    source,
                    history.binding().output.clone(),
                    &decision,
                    history.binding().decision_event_digest,
                )
                .ok()
            })
            .is_some_and(|binding| binding == *history.binding());
        if current_output.is_err() || !source_equal {
            return Err(Error::AdmissionChanged {
                recovery: Some(Box::new(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append),
                )),
            });
        }
        Ok(append)
    }
}

fn capture_attempt(
    history: &RecoveredCanonicalProviderOutputV1,
) -> Result<CanonicalProviderOutputCaptureAttemptV1, Error> {
    let retained = history.intent();
    let signed = retained.signed_outcome().map_err(prompt_error)?;
    Ok(CanonicalProviderOutputCaptureAttemptV1 {
        binding: history.binding().clone(),
        intent: CanonicalProviderOutputAppendIntentV1 {
            predecessor: retained.predecessor(),
            outcome: signed.outcome,
            evidence: signed.outcome_evidence,
        },
        relation_evidence: signed.relation_evidence,
    })
}

fn historical_append(
    writer: &LedgerWriter,
    history: &RecoveredCanonicalProviderOutputV1,
) -> Result<Option<HistoricalAppendReceiptV1>, Error> {
    let retained = history.intent();
    let decision = retained.original_decision().map_err(prompt_error)?;
    let original = writer
        .historical_decision_receipt(decision.predecessor, &decision.decision, &decision.evidence)?
        .ok_or(Error::Binding("original Decision history absent"))?;
    let ack = &history.binding().output.original_policy.append;
    if original.state != HistoricalAppendStateV1::WitnessAcknowledged
        || original.ledger_binding_digest != retained.ledger_binding_digest()
        || original.append.sequence != ack.sequence
        || original.append.event_digest != ack.event_digest
        || original.append.chain_digest != ack.chain_digest
    {
        return Err(Error::Binding("original Decision ACK/Ledger changed"));
    }
    let signed = retained.signed_outcome().map_err(prompt_error)?;
    let existing = writer.historical_outcome_receipt(
        retained.predecessor(),
        &signed.outcome,
        &signed.outcome_evidence,
    )?;
    if existing
        .as_ref()
        .is_some_and(|value| value.ledger_binding_digest != retained.ledger_binding_digest())
    {
        return Err(Error::Binding("historical Outcome Ledger changed"));
    }
    if let Some(ack) = retained.acknowledgement().map_err(prompt_error)? {
        let actual = existing
            .as_ref()
            .ok_or(Error::Binding("retained ACK absent from original Ledger"))?;
        if actual.state != HistoricalAppendStateV1::WitnessAcknowledged
            || actual.append.sequence != ack.sequence
            || actual.append.event_digest != ack.event_digest
            || actual.append.chain_digest != ack.chain_digest
        {
            return Err(Error::Binding("retained Outcome ACK changed"));
        }
    }
    Ok(existing)
}

fn acknowledged_history(existing: HistoricalAppendReceiptV1) -> Result<AppendReceipt, Error> {
    if existing.state != HistoricalAppendStateV1::WitnessAcknowledged {
        return Err(Error::AdmissionChanged {
            recovery: Some(Box::new(SharedTerminalRuntimeRecoveryV1::HistoricalAppend(
                existing,
            ))),
        });
    }
    Ok(existing.append)
}
