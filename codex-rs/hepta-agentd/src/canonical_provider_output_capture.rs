//! Observe canonical Core output and commit through the original learning writer.
//! The independent Observer supplies usefulness; no Objective phase is invented.

use std::sync::Arc;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeRecoveryV1;
use crate::AgentdState;
use crate::CanonicalProviderOutputFactsV1;
use crate::NativeTerminalDecisionV1;
use crate::SignedNativeTerminalOutcomeV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "canonical_provider_output_recovery.rs"]
mod durable;
#[path = "canonical_provider_output_recovery_protocol.rs"]
mod recovery_protocol;
#[path = "canonical_provider_output_recovery_verify.rs"]
mod verify;
pub use recovery_protocol::CanonicalProviderOutputPendingIntentV1;
pub use recovery_protocol::CanonicalProviderOutputRecoveryV1;

#[path = "canonical_provider_output_capture_protocol.rs"]
mod protocol;
pub use protocol::CanonicalProviderOutputAppendIntentV1;
pub use protocol::CanonicalProviderOutputCaptureAcknowledgementV1;
pub use protocol::CanonicalProviderOutputCaptureAttemptV1;
pub use protocol::CanonicalProviderOutputCaptureBindingV1;
pub use protocol::PreparedCanonicalProviderOutputCaptureV1;
pub use protocol::canonical_provider_output_capture_payload_v1;
pub use protocol::canonical_provider_output_outcome_relation_payload_v1;

/// The existing signed Decision shape, with no native-worker phase assertion.
pub type CanonicalProviderOutputDecisionV1 = NativeTerminalDecisionV1;
/// The existing two Observer signatures; the relation uses the new exact domain.
pub type SignedCanonicalProviderOutputOutcomeV1 = SignedNativeTerminalOutcomeV1;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn prepare_canonical_provider_output(
        &self,
        policy_id: Sha256Digest,
        run_id: StableId,
        host_attempt_id: String,
        decision: CanonicalProviderOutputDecisionV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<PreparedCanonicalProviderOutputCaptureV1, Error> {
        Self::require_admission(state, cancellation)?;
        let observed = state
            .observe_canonical_provider_output(&run_id, &host_attempt_id)
            .await?;
        let source = self.replay.read_source(&policy_id).await?;
        observed.require_current(state).await?;
        self.learning.with_writer(|writer| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            observed.require_current_without_io(state)?;
            let (event, ledger_binding_digest) =
                require_original_decision(writer, observed.facts(), &decision)?;
            let binding = bind_current_source(&source, observed.facts().clone(), &decision, event)?;
            let predecessor = writer.snapshot()?.head_digest;
            Ok(PreparedCanonicalProviderOutputCaptureV1 {
                owner: Arc::clone(&self.identity),
                observed,
                ledger_binding_digest,
                binding,
                decision,
                predecessor,
                policy_id,
            })
        })?
    }

    pub(super) async fn commit_canonical_provider_output(
        &self,
        prepared: PreparedCanonicalProviderOutputCaptureV1,
        signed: SignedCanonicalProviderOutputOutcomeV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<AppendReceipt, Error> {
        if !Arc::ptr_eq(&prepared.owner, &self.identity) {
            return Err(Error::Binding("canonical capture runtime owner"));
        }
        let source = self
            .replay
            .read_source(&prepared.policy_id)
            .await
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))?;
        prepared
            .observed
            .require_current(state)
            .await
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))?;
        let prompt = state.prompt_pipeline_owner().runtime_owner();
        let (append, retained) = self
            .learning
            .with_writer(|writer| -> Result<_, Error> {
                let now = durable::admit_prepared(
                    &prepared,
                    &signed,
                    state,
                    cancellation,
                    &source,
                    writer,
                )
                .map_err(|error| Error::CaptureRefused(Box::new(error)))?;
                let intent = crate::prompt_runtime::StoredCanonicalLearningIntent::from_verified(
                    &prepared.binding,
                    &prepared.decision,
                    prepared.predecessor,
                    prepared.ledger_binding_digest,
                    &signed,
                    now,
                )
                .map_err(durable::prompt_error)?;
                let retained = prompt
                    .persist_canonical_learning_intent(intent)
                    .map_err(durable::prompt_error)?;
                // The actual Prompt fsync precedes this CAS. No old verification
                // time is reused to extend current authorization after that I/O.
                let now = durable::admit_prepared(
                    &prepared,
                    &signed,
                    state,
                    cancellation,
                    &source,
                    writer,
                )
                .map_err(|error| Error::CaptureRefused(Box::new(error)))?;
                let existing = writer.historical_outcome_receipt(
                    prepared.predecessor,
                    &signed.outcome,
                    &signed.outcome_evidence,
                )?;
                let append = if let Some(existing) = existing {
                    if existing.ledger_binding_digest != prepared.ledger_binding_digest {
                        return Err(Error::Binding("original completed Ledger changed"));
                    }
                    if existing.state != HistoricalAppendStateV1::WitnessAcknowledged {
                        return Err(Error::AdmissionChanged {
                            recovery: Some(Box::new(
                                SharedTerminalRuntimeRecoveryV1::HistoricalAppend(existing),
                            )),
                        });
                    }
                    if retained
                        .acknowledgement()
                        .map_err(durable::prompt_error)?
                        .is_some_and(|ack| {
                            ack.sequence != existing.append.sequence
                                || ack.event_digest != existing.append.event_digest
                                || ack.chain_digest != existing.append.chain_digest
                        })
                    {
                        return Err(Error::Binding("retained original Outcome ACK changed"));
                    }
                    existing.append
                } else {
                    if retained
                        .acknowledgement()
                        .map_err(durable::prompt_error)?
                        .is_some()
                    {
                        return Err(Error::Binding("retained original Outcome ACK is missing"));
                    }
                    writer.append_outcome(
                        prepared.predecessor,
                        signed.outcome,
                        &signed.outcome_evidence,
                        now,
                    )?
                };
                Ok((append, retained))
            })
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))??;
        #[cfg(test)]
        {
            // Reuse the existing post-append fault seam. It cannot enable a
            // disabled producer and occurs after the real writer's actual CAS.
            let pause = self
                .retrieval_post_append_pause
                .lock()
                .expect("test pause lock")
                .take();
            if let Some(pause) = pause {
                pause.entered.notify_one();
                pause.release.notified().await;
            }
        }
        if prompt
            .acknowledge_canonical_learning_intent(&retained, &append)
            .is_err()
        {
            return Err(Error::AdmissionChanged {
                recovery: Some(Box::new(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append),
                )),
            });
        }

        // Independent domains are checked again. Failure retains the actual append;
        // a caller must reconcile that receipt, never repeat the external request.
        let current_output = prepared.observed.require_current(state).await;
        let current_source = self.replay.read_source(&prepared.policy_id).await;
        let source_equal = current_source
            .as_ref()
            .ok()
            .and_then(|source| {
                bind_current_source(
                    source,
                    prepared.observed.facts().clone(),
                    &prepared.decision,
                    prepared.binding.decision_event_digest,
                )
                .ok()
            })
            .is_some_and(|binding| binding == prepared.binding);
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

fn require_original_decision(
    writer: &LedgerWriter,
    facts: &CanonicalProviderOutputFactsV1,
    original: &CanonicalProviderOutputDecisionV1,
) -> Result<(Digest32, Digest32), Error> {
    let decision = &original.decision;
    if decision.record_id != facts.original_policy.production_record_id
        || decision.episode_id.as_str() != facts.snapshot.run_id
        || decision.objective_digest.to_string() != facts.snapshot.objective_digest
        || decision.run_snapshot_digest.to_string() != facts.snapshot.artifact_set_digest
        || decision.selected_candidate_id != facts.selected_candidate_id
        || decision.selected_propensity != facts.selected_propensity
    {
        return Err(Error::Binding(
            "canonical original Decision and actual selection",
        ));
    }
    let historical = writer
        .historical_decision_receipt(original.predecessor, decision, &original.evidence)?
        .ok_or(Error::Binding("canonical original Decision missing"))?;
    // The historical API reports IdempotentReplay, while the retained original
    // ACK may have been Appended. Compare its immutable append identity exactly.
    if historical.state != HistoricalAppendStateV1::WitnessAcknowledged
        || historical.append.sequence != facts.original_policy.append.sequence
        || historical.append.event_digest != facts.original_policy.append.event_digest
        || historical.append.chain_digest != facts.original_policy.append.chain_digest
    {
        return Err(Error::Binding("canonical original Decision unacknowledged"));
    }
    writer.verify_active_decision_binding(&decision.record_id, &decision.episode_id)?;
    Ok((
        historical.append.event_digest,
        historical.ledger_binding_digest,
    ))
}

fn bind_current_source(
    source: &SharedExperienceUseV1,
    output: CanonicalProviderOutputFactsV1,
    original: &CanonicalProviderOutputDecisionV1,
    event: Digest32,
) -> Result<CanonicalProviderOutputCaptureBindingV1, Error> {
    let SharedExperiencePurposeV1::Replay {
        parameter_scope,
        artifact_consumer,
    } = source.purpose()
    else {
        return Err(Error::Binding(
            "canonical capture requires actual Replay permission",
        ));
    };
    let parse = |text: &str| {
        text.parse()
            .map_err(|_| Error::Binding("canonical source digest"))
    };
    let binding = CanonicalProviderOutputCaptureBindingV1 {
        output,
        decision_record_id: original.decision.record_id.clone(),
        decision_event_digest: event,
        decision_support_digest: original.decision.support_digest,
        decision_snapshot_digest: original.decision.run_snapshot_digest,
        source_owner: source.owner_id().clone(),
        source_policy_id: parse(source.policy_id().as_str())?,
        source_policy_revision: source.policy_revision(),
        source_support_digest: parse(source.source_support_digest().as_str())?,
        consumer: source.consumer().agent_id().clone(),
        consumer_workspace_digest: parse(source.consumer().workspace_sha256().as_str())?,
        parameter_scope: parameter_scope.clone(),
        artifact_consumer: artifact_consumer.clone(),
    };
    canonical_provider_output_capture_payload_v1(&binding)?;
    Ok(binding)
}
