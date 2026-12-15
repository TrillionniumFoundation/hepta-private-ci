//! Current-source preparation and signed Outcome commit on the existing owner.
//!
//! Memory calls run outside the synchronous ledger mutex. The before/after
//! source checks are not a global cross-store lock; a known durable append is
//! preserved if source access or live admission changes after it commits.

use std::sync::Arc;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeRecoveryV1;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use crate::AgentdState;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "native_terminal_capture_protocol.rs"]
mod protocol;
pub use protocol::*;

#[path = "native_terminal_capture_wire.rs"]
mod wire;
pub use wire::NativeTerminalSignedOutcomeWireV1;
pub use wire::decode_native_terminal_capture_payload_v1;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn prepare_native_terminal(
        &self,
        policy_id: Sha256Digest,
        observation: NativeTerminalObservationV1,
        decision: NativeTerminalDecisionV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<PreparedNativeTerminalCaptureV1, Error> {
        let source = self.replay.read_source(&policy_id).await?;
        self.learning.with_writer(|writer| {
            Self::require_admission(state, cancellation)?;
            let run = state.native_terminal_capture_run(&observation)?;
            let (event, ledger_binding_digest) =
                require_original_decision(writer, &observation, &decision)?;
            let binding = bind_current_source(&source, observation, &decision, event, run)?;
            Ok(PreparedNativeTerminalCaptureV1 {
                owner: Arc::clone(&self.identity),
                ledger_binding_digest,
                binding,
                decision,
                predecessor: writer.snapshot()?.head_digest,
                policy_id,
                lifecycle: NativeTerminalLifecycle::Live,
            })
        })?
    }

    pub(super) async fn commit_native_terminal(
        &self,
        prepared: PreparedNativeTerminalCaptureV1,
        signed: SignedNativeTerminalOutcomeV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<AppendReceipt, Error> {
        if !Arc::ptr_eq(&prepared.owner, &self.identity) {
            return Err(Error::Binding("native capture runtime owner"));
        }
        let source = self
            .replay
            .read_source(&prepared.policy_id)
            .await
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))?;
        let append = self
            .learning
            .with_writer(|writer| -> Result<AppendReceipt, Error> {
                let admission = (|| -> Result<u64, Error> {
                    Self::require_admission(state, cancellation)?;
                    require_current_capture(writer, state, &prepared, &source)?;
                    require_observer(writer, &prepared.binding, &signed)
                })();
                let now = admission.map_err(|error| Error::CaptureRefused(Box::new(error)))?;
                Ok(writer.append_outcome(
                    prepared.predecessor,
                    signed.outcome,
                    &signed.outcome_evidence,
                    now,
                )?)
            })
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))??;

        let post_source = self.replay.read_source(&prepared.policy_id).await;
        let unchanged = post_source
            .as_ref()
            .ok()
            .and_then(|source| {
                bind_current_source(
                    source,
                    prepared.binding.observation.clone(),
                    &prepared.decision,
                    prepared.binding.decision_event_digest,
                    prepared.binding.run.clone(),
                )
                .ok()
            })
            .is_some_and(|current| current == prepared.binding);
        if !unchanged || require_generation(&prepared, state).is_err() {
            return Err(Error::AdmissionChanged {
                recovery: Some(Box::new(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append),
                )),
            });
        }
        Ok(append)
    }

    pub(super) async fn refresh_native_terminal(
        &self,
        mut prepared: PreparedNativeTerminalCaptureV1,
        signed: SignedNativeTerminalOutcomeV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        if !Arc::ptr_eq(&prepared.owner, &self.identity) {
            return Err(Error::Binding("native capture runtime owner"));
        }
        native_terminal_outcome_relation_payload_v1(&prepared.binding, &signed.outcome)?;
        // Exact history precedes any fresh permission or predecessor. A mismatched
        // recorded intent fails here; it must never be silently rebased.
        let historical = self.learning.with_writer(|writer| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            let (_, ledger_binding) = original_decision_receipt(
                writer,
                &prepared.binding.observation,
                &prepared.decision,
            )?;
            if ledger_binding != prepared.ledger_binding_digest {
                return Err(Error::Binding("native capture ledger owner changed"));
            }
            Ok(writer.historical_outcome_receipt(
                prepared.predecessor,
                &signed.outcome,
                &signed.outcome_evidence,
            )?)
        })??;
        if let Some(receipt) = historical {
            return Ok(Reply::HistoricalAppend(Some(Box::new(receipt))));
        }
        let source = self
            .replay
            .read_source(&prepared.policy_id)
            .await
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))?;
        self.learning
            .with_writer(|writer| -> Result<Reply, Error> {
                let admission = (|| -> Result<(), Error> {
                    Self::require_admission(state, cancellation)?;
                    // Preparation already verified the original run's actual terminal.
                    // Releasing its slot cannot replace that fact with a newer run.
                    prepared.lifecycle = NativeTerminalLifecycle::Retained;
                    require_current_capture(writer, state, &prepared, &source)?;
                    require_observer(writer, &prepared.binding, &signed)?;
                    Ok(())
                })();
                admission.map_err(|error| Error::CaptureRefused(Box::new(error)))?;
                // The other authorized ledger caller may have committed during Memory
                // I/O. Recheck history under the same mutex used to sample the new CAS.
                if let Some(receipt) = writer.historical_outcome_receipt(
                    prepared.predecessor,
                    &signed.outcome,
                    &signed.outcome_evidence,
                )? {
                    return Ok(Reply::HistoricalAppend(Some(Box::new(receipt))));
                }
                prepared.predecessor = writer.snapshot()?.head_digest;
                Ok(Reply::NativeTerminalPrepared(Box::new(prepared)))
            })?
    }
}

fn require_generation(
    prepared: &PreparedNativeTerminalCaptureV1,
    state: &AgentdState,
) -> Result<(), Error> {
    let observation = &prepared.binding.observation;
    if state.identity().agent_id != observation.agent_id
        || state.identity().spawn_generation != observation.spawn_generation
        || state.current_generation()? != prepared.binding.run.generation
    {
        return Err(Error::Binding("native capture generation changed"));
    }
    Ok(())
}

fn require_current_capture(
    writer: &LedgerWriter,
    state: &AgentdState,
    prepared: &PreparedNativeTerminalCaptureV1,
    source: &SharedExperienceUseV1,
) -> Result<(), Error> {
    require_generation(prepared, state)?;
    let run = match prepared.lifecycle {
        NativeTerminalLifecycle::Live => {
            state.native_terminal_capture_run(&prepared.binding.observation)?
        }
        NativeTerminalLifecycle::Retained => prepared.binding.run.clone(),
    };
    let (event, ledger_binding) =
        require_original_decision(writer, &prepared.binding.observation, &prepared.decision)?;
    if ledger_binding != prepared.ledger_binding_digest {
        return Err(Error::Binding("native capture ledger owner changed"));
    }
    let current = bind_current_source(
        source,
        prepared.binding.observation.clone(),
        &prepared.decision,
        event,
        run,
    )?;
    if current != prepared.binding {
        return Err(Error::Binding("native capture source/run changed"));
    }
    Ok(())
}

fn require_observer(
    writer: &LedgerWriter,
    binding: &NativeTerminalCaptureBindingV1,
    signed: &SignedNativeTerminalOutcomeV1,
) -> Result<u64, Error> {
    let payload = native_terminal_outcome_relation_payload_v1(binding, &signed.outcome)?;
    // Both signatures use the live owner's trust, sampled after Memory I/O and
    // writer acquisition. The ledger additionally enforces Generator independence.
    let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
    let verifier = writer.verifier();
    let observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &signed.outcome_evidence,
            &outcome_signing_payload_v2(&signed.outcome),
            now,
        )
        .map_err(codex_hepta_learning_ledger::ProductionLedgerError::from)?;
    let relation = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &signed.relation_evidence,
            &payload,
            now,
        )
        .map_err(codex_hepta_learning_ledger::ProductionLedgerError::from)?;
    if observer.principal() != relation.principal()
        || observer.controller_id() != relation.controller_id()
    {
        return Err(Error::Binding("native relation original Observer identity"));
    }
    Ok(now)
}

fn require_original_decision(
    writer: &LedgerWriter,
    observation: &NativeTerminalObservationV1,
    original: &NativeTerminalDecisionV1,
) -> Result<(Digest32, Digest32), Error> {
    let binding = original_decision_receipt(writer, observation, original)?;
    writer.verify_active_decision_binding(
        &original.decision.record_id,
        &original.decision.episode_id,
    )?;
    Ok(binding)
}

fn original_decision_receipt(
    writer: &LedgerWriter,
    observation: &NativeTerminalObservationV1,
    original: &NativeTerminalDecisionV1,
) -> Result<(Digest32, Digest32), Error> {
    if original.decision.episode_id != observation.run_id {
        return Err(Error::Binding("native run original Decision episode"));
    }
    let historical = writer
        .historical_decision_receipt(original.predecessor, &original.decision, &original.evidence)?
        .ok_or(Error::Binding("native original Decision missing"))?;
    if historical.state != HistoricalAppendStateV1::WitnessAcknowledged {
        return Err(Error::Binding("native original Decision unacknowledged"));
    }
    Ok((
        historical.append.event_digest,
        historical.ledger_binding_digest,
    ))
}

fn bind_current_source(
    source: &SharedExperienceUseV1,
    observation: NativeTerminalObservationV1,
    original: &NativeTerminalDecisionV1,
    event: Digest32,
    run: NativeTerminalRunBindingV1,
) -> Result<NativeTerminalCaptureBindingV1, Error> {
    let SharedExperiencePurposeV1::Replay {
        parameter_scope,
        artifact_consumer,
    } = source.purpose()
    else {
        return Err(Error::Binding("native capture requires Replay"));
    };
    let parse = |text: &str| {
        text.parse()
            .map_err(|_| Error::Binding("native capture source digest"))
    };
    let binding = NativeTerminalCaptureBindingV1 {
        observation,
        run,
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
    native_terminal_capture_payload_v1(&binding)?;
    Ok(binding)
}
