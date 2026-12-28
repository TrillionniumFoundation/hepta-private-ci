//! Retrieval-specific prepare/commit through the two existing owner handles.
//! No second writer is opened. Cross-owner observations are rechecked before
//! append and afterwards; they are never represented as one atomic transaction.

use std::sync::Arc;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use tokio_util::sync::CancellationToken;

use super::NativeTerminalDecisionV1;
use super::NativeTerminalObservationV1;
use super::SignedNativeTerminalOutcomeV1;
use super::bind_current_source;
use super::require_original_decision;
use crate::AgentdState;
use crate::CognitiveRetrievalAssignmentCurrentV1;
use crate::CognitiveRetrievalAssignmentSelectorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

#[path = "native_retrieval_terminal_capture_protocol.rs"]
mod protocol;
pub use protocol::NativeRetrievalTerminalCaptureBindingV2;
pub use protocol::NativeRetrievalTerminalInputV1;
pub use protocol::NativeRetrievalTerminalUseV1;
pub use protocol::PreparedNativeRetrievalTerminalCaptureV2;
pub use protocol::decode_native_retrieval_terminal_capture_payload_v2;
pub use protocol::native_retrieval_terminal_capture_payload_v2;
pub use protocol::native_retrieval_terminal_outcome_relation_payload_v2;

impl SharedTerminalRuntimeOwnerV1 {
    pub(in crate::shared_terminal_runtime) async fn prepare_native_retrieval_terminal(
        &self,
        policy_id: Sha256Digest,
        observation: NativeTerminalObservationV1,
        decision: NativeTerminalDecisionV1,
        retrieval: NativeRetrievalTerminalInputV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<PreparedNativeRetrievalTerminalCaptureV2, Error> {
        retrieval.validate(&observation)?;
        let NativeRetrievalTerminalInputV1 {
            selector,
            native_use,
        } = retrieval;
        let retrieval = current_retrieval_assignment(state, selector).await?;
        let original = self
            .prepare_native_terminal(policy_id, observation, decision, state, cancellation)
            .await?;
        let binding = NativeRetrievalTerminalCaptureBindingV2 {
            terminal: original.binding.clone(),
            retrieval,
            native_use,
            learning_ledger_binding_digest: original.ledger_binding_digest,
        };
        native_retrieval_terminal_capture_payload_v2(&binding)?;
        Ok(PreparedNativeRetrievalTerminalCaptureV2 { original, binding })
    }

    pub(in crate::shared_terminal_runtime) async fn commit_native_retrieval_terminal(
        &self,
        prepared: PreparedNativeRetrievalTerminalCaptureV2,
        signed: SignedNativeTerminalOutcomeV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<AppendReceipt, Error> {
        let original = &prepared.original;
        if !Arc::ptr_eq(&original.owner, &self.identity) {
            return Err(Error::Binding("retrieval capture runtime owner"));
        }
        // Never acquire the retrieval writer while holding the learning writer.
        let current =
            current_retrieval_assignment(state, prepared.binding.retrieval.selector.clone())
                .await
                .map_err(|error| Error::CaptureRefused(Box::new(error)))?;
        require_same_assignment(&prepared.binding.retrieval, &current)
            .map_err(|error| Error::CaptureRefused(Box::new(error)))?;
        let source = self
            .replay
            .read_source(&original.policy_id)
            .await
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))?;
        let append = self
            .learning
            .with_writer(|writer| -> Result<AppendReceipt, Error> {
                let admission = (|| -> Result<u64, Error> {
                    Self::require_admission(state, cancellation)?;
                    let run = state.native_terminal_capture_run(&original.binding.observation)?;
                    let (event, ledger_binding_digest) = require_original_decision(
                        writer,
                        &original.binding.observation,
                        &original.decision,
                    )?;
                    if ledger_binding_digest != prepared.binding.learning_ledger_binding_digest {
                        return Err(Error::Binding("retrieval capture learning Ledger changed"));
                    }
                    let current = bind_current_source(
                        &source,
                        original.binding.observation.clone(),
                        &original.decision,
                        event,
                        run,
                    )?;
                    if current != original.binding {
                        return Err(Error::Binding("retrieval capture source/run changed"));
                    }
                    // Sign the prepared observed frontier. Fresh reads establish the
                    // same active row; unrelated witness advancement is allowed.
                    let payload = native_retrieval_terminal_outcome_relation_payload_v2(
                        &prepared.binding,
                        &signed.outcome,
                    )?;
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
                        return Err(Error::Binding(
                            "retrieval relation original Observer identity",
                        ));
                    }
                    Ok(now)
                })();
                let now = admission.map_err(|error| Error::CaptureRefused(Box::new(error)))?;
                Ok(writer.append_outcome(
                    original.predecessor,
                    signed.outcome,
                    &signed.outcome_evidence,
                    now,
                )?)
            })
            .map_err(|error| Error::CaptureRefused(Box::new(error.into())))??;

        #[cfg(test)]
        {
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

        // A post-append refusal retains the real receipt. It cannot undo a
        // committed Outcome or permit a caller to resubmit the external effect.
        let post_retrieval =
            current_retrieval_assignment(state, prepared.binding.retrieval.selector.clone()).await;
        let post_source = self.replay.read_source(&original.policy_id).await;
        let same_retrieval = post_retrieval.as_ref().ok().is_some_and(|current| {
            require_same_assignment(&prepared.binding.retrieval, current).is_ok()
        });
        let same_source = post_source
            .as_ref()
            .ok()
            .and_then(|source| {
                bind_current_source(
                    source,
                    original.binding.observation.clone(),
                    &original.decision,
                    original.binding.decision_event_digest,
                    original.binding.run.clone(),
                )
                .ok()
            })
            .is_some_and(|current| current == original.binding);
        if !same_retrieval || !same_source {
            return Err(Error::AdmissionChanged {
                recovery: Some(Box::new(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append),
                )),
            });
        }
        Ok(append)
    }
}

async fn current_retrieval_assignment(
    state: &AgentdState,
    selector: CognitiveRetrievalAssignmentSelectorV1,
) -> Result<CognitiveRetrievalAssignmentCurrentV1, Error> {
    let sink = state
        .cognitive_retrieval_learning
        .get()
        .cloned()
        .ok_or(Error::Binding("retrieval capture owner not configured"))?;
    let owner = state.identity().agent_id.clone();
    tokio::task::spawn_blocking(move || sink.current_assignment_selector(&owner, &selector))
        .await
        .map_err(|_| Error::Binding("retrieval owner read task"))?
        .map_err(|_| Error::Binding("retrieval assignment no longer current"))
}

fn require_same_assignment(
    prepared: &CognitiveRetrievalAssignmentCurrentV1,
    current: &CognitiveRetrievalAssignmentCurrentV1,
) -> Result<(), Error> {
    current
        .validate()
        .map_err(|_| Error::Binding("retrieval current witness"))?;
    if current.selector != prepared.selector
        || current.witness_sequence < prepared.witness_sequence
        || (current.witness_sequence == prepared.witness_sequence
            && current.witness_chain_digest != prepared.witness_chain_digest)
    {
        return Err(Error::Binding(
            "retrieval capture original assignment changed",
        ));
    }
    Ok(())
}
