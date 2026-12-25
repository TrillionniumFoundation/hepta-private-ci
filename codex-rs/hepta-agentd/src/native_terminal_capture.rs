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
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeRecoveryV1;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "native_terminal_capture_protocol.rs"]
mod protocol;
pub use protocol::*;

#[path = "native_terminal_capture_wire.rs"]
mod wire;
pub use wire::NativeTerminalSignedOutcomeWireV1;
pub use wire::decode_native_terminal_capture_payload_v1;

#[path = "native_capture_preflight.rs"]
mod preflight;
pub(crate) use preflight::NativeCaptureAdmissionV1;

#[path = "native_capture_decision_admission.rs"]
mod decision_admission;

/// Capture borrows the same single ledger writer as its enclosing host. The
/// opaque identity is never reconstructed from wire data or a matching digest.
pub(crate) struct NativeTerminalCaptureOwnerV1 {
    replay: AgentdSharedReplayHostV1,
    learning: Arc<IntuitionPolicyLearningSink>,
    identity: Arc<()>,
}

impl NativeTerminalCaptureOwnerV1 {
    pub(crate) fn new(
        replay: AgentdSharedReplayHostV1,
        learning: Arc<IntuitionPolicyLearningSink>,
        identity: Arc<()>,
    ) -> Self {
        Self {
            replay,
            learning,
            identity,
        }
    }

    pub(crate) fn require_admission(
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<(), Error> {
        if state.automation_admission_ready()? && !cancellation.is_cancelled() {
            Ok(())
        } else {
            Err(Error::NotReady)
        }
    }

    pub(crate) async fn prepare_native_terminal(
        &self,
        policy_id: Sha256Digest,
        observation: NativeTerminalObservationV1,
        decision: NativeTerminalDecisionV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<PreparedNativeTerminalCaptureV1, Error> {
        self.prepare_native_terminal_with_run(
            policy_id,
            observation,
            decision,
            /*admitted_run*/ None,
            state,
            cancellation,
        )
        .await
    }

    async fn prepare_native_terminal_with_run(
        &self,
        policy_id: Sha256Digest,
        observation: NativeTerminalObservationV1,
        decision: NativeTerminalDecisionV1,
        admitted_run: Option<crate::lane_b_runtime::RunSnapshotPinV1>,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<PreparedNativeTerminalCaptureV1, Error> {
        let source = self.replay.read_source(&policy_id).await?;
        self.learning.with_writer(|writer| {
            Self::require_admission(state, cancellation)?;
            let run_guard =
                state.native_terminal_capture_run(&observation, admitted_run.as_ref())?;
            let run = run_guard.binding().clone();
            let (event, ledger_binding_digest) =
                require_original_decision(writer, &observation.run_id, &decision)?;
            require_source_time(&source, SharedTerminalClockV1::NativeMilliseconds.now()?)?;
            let binding = bind_current_source(&source, observation, &decision, event, run)?;
            let prepared = PreparedNativeTerminalCaptureV1 {
                owner: Arc::clone(&self.identity),
                ledger_binding_digest,
                binding,
                decision,
                predecessor: writer.snapshot()?.head_digest,
                policy_id,
                admission_deadline_ms: None,
                admitted_run,
            };
            drop(run_guard);
            Ok(prepared)
        })?
    }

    pub(crate) async fn commit_native_terminal(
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
                let run_guard = (|| -> Result<_, Error> {
                    Self::require_admission(state, cancellation)?;
                    Ok(state.native_terminal_capture_run(
                        &prepared.binding.observation,
                        prepared.admitted_run.as_ref(),
                    )?)
                })()
                .map_err(|error| Error::CaptureRefused(Box::new(error)))?;
                let admission = (|| -> Result<u64, Error> {
                    let run = run_guard.binding().clone();
                    let (event, ledger_binding_digest) = require_original_decision(
                        writer,
                        &prepared.binding.observation.run_id,
                        &prepared.decision,
                    )?;
                    if ledger_binding_digest != prepared.ledger_binding_digest {
                        return Err(Error::Binding("native capture ledger owner changed"));
                    }
                    let current = bind_current_source(
                        &source,
                        prepared.binding.observation.clone(),
                        &prepared.decision,
                        event,
                        run,
                    )?;
                    if current != prepared.binding {
                        return Err(Error::Binding("native capture source/run changed"));
                    }
                    let payload =
                        native_terminal_outcome_relation_payload_v1(&current, &signed.outcome)?;
                    // Both signatures are checked using the same live owner's trust.
                    // Sample after Memory I/O, writer acquisition and witness reads.
                    let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
                    require_source_time(&source, now)?;
                    if prepared
                        .admission_deadline_ms
                        .is_some_and(|deadline| now >= deadline)
                    {
                        return Err(Error::Binding(
                            "native capture preflight expired before append",
                        ));
                    }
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
                })();
                let now = admission.map_err(|error| Error::CaptureRefused(Box::new(error)))?;
                let append = writer.append_outcome(
                    prepared.predecessor,
                    signed.outcome,
                    &signed.outcome_evidence,
                    now,
                )?;
                drop(run_guard);
                Ok(append)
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
        if !unchanged {
            return Err(Error::AdmissionChanged {
                recovery: Some(Box::new(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append),
                )),
            });
        }
        Ok(append)
    }
}

// Fresh Memory reads remain necessary for revocation/revision. This additional
// check covers the already known receipt window after writer-lock waiting.
fn require_source_time(source: &SharedExperienceUseV1, now_ms: u64) -> Result<(), Error> {
    let seconds = i64::try_from(now_ms / 1_000)
        .map_err(|_| Error::Binding("native capture source clock overflow"))?;
    source
        .revalidate_time_window(seconds)
        .map_err(crate::SharedTerminalCellError::from)?;
    Ok(())
}

fn require_original_decision(
    writer: &LedgerWriter,
    run_id: &StableId,
    original: &NativeTerminalDecisionV1,
) -> Result<(Digest32, Digest32), Error> {
    if &original.decision.episode_id != run_id {
        return Err(Error::Binding("native run original Decision episode"));
    }
    let historical = writer
        .historical_decision_receipt(original.predecessor, &original.decision, &original.evidence)?
        .ok_or(Error::Binding("native original Decision missing"))?;
    if historical.state != HistoricalAppendStateV1::WitnessAcknowledged {
        return Err(Error::Binding("native original Decision unacknowledged"));
    }
    writer.verify_active_decision_binding(
        &original.decision.record_id,
        &original.decision.episode_id,
    )?;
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
