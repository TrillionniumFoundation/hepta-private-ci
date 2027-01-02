//! Re-read the typed assignment through the configured original owner.
//! Cross-owner before/after reads are not an atomic multi-store transaction.

use codex_hepta_agent_protocol::cognitive_learning::RetrievalWitnessV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_types::Digest32;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

use super::NativeTerminalDecisionV1;
use super::NativeTerminalObservationV1;
use super::SignedNativeTerminalOutcomeV1;
use crate::AgentdState;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1;
use crate::cognitive_retrieval_learning::wire as projection;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

#[path = "native_typed_retrieval_protocol.rs"]
mod protocol;
pub use protocol::*;

impl SharedTerminalRuntimeOwnerV1 {
    pub(in crate::shared_terminal_runtime) async fn prepare_native_typed_retrieval(
        &self,
        policy_id: Sha256Digest,
        observation: NativeTerminalObservationV1,
        decision: NativeTerminalDecisionV1,
        input: NativeTypedRetrievalInputV3,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<PreparedNativeTypedRetrievalCaptureV3, Error> {
        input.validate(&observation)?;
        let (predecessor, witness) = current_assignment(state, input.clone()).await?;
        let original = self
            .prepare_native_terminal(policy_id, observation, decision, state, cancellation)
            .await?;
        let binding = NativeTypedRetrievalCaptureBindingV3 {
            terminal: original.binding.clone(),
            input,
            original_retrieval_predecessor: predecessor,
            retrieval_witness: witness,
            learning_ledger_binding_digest: original.ledger_binding_digest,
        };
        native_typed_retrieval_capture_payload_v3(&binding)?;
        Ok(PreparedNativeTypedRetrievalCaptureV3 { original, binding })
    }

    pub(in crate::shared_terminal_runtime) async fn commit_native_typed_retrieval(
        &self,
        prepared: PreparedNativeTypedRetrievalCaptureV3,
        signed: SignedNativeTerminalOutcomeV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<AppendReceipt, Error> {
        if !Arc::ptr_eq(&prepared.original.owner, &self.identity) {
            return Err(Error::Binding("typed retrieval runtime owner"));
        }
        require_current(state, &prepared.binding)
            .await
            .map_err(|error| Error::CaptureRefused(Box::new(error)))?;
        let append = self
            .commit_native_terminal_relation(
                prepared.original,
                signed,
                state,
                cancellation,
                |current, outcome| {
                    if current != &prepared.binding.terminal {
                        return Err(Error::Binding("typed retrieval source/run changed"));
                    }
                    native_typed_retrieval_outcome_relation_payload_v3(&prepared.binding, outcome)
                },
            )
            .await?;
        if require_current(state, &prepared.binding).await.is_err() {
            return Err(Error::AdmissionChanged {
                recovery: Some(Box::new(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append),
                )),
            });
        }
        Ok(append)
    }
}

async fn require_current(
    state: &AgentdState,
    binding: &NativeTypedRetrievalCaptureBindingV3,
) -> Result<(), Error> {
    let (predecessor, witness) = current_assignment(state, binding.input.clone()).await?;
    if predecessor != binding.original_retrieval_predecessor
        || witness.sequence < binding.retrieval_witness.sequence
        || (witness.sequence == binding.retrieval_witness.sequence
            && witness.chain_digest != binding.retrieval_witness.chain_digest)
    {
        return Err(Error::Binding(
            "typed retrieval original row/frontier changed",
        ));
    }
    Ok(())
}

async fn current_assignment(
    state: &AgentdState,
    input: NativeTypedRetrievalInputV3,
) -> Result<(Digest32, RetrievalWitnessV2), Error> {
    if input.retrieval.key.owner_agent_id != state.identity().agent_id {
        return Err(Error::Binding("typed retrieval configured owner"));
    }
    let sink = state
        .cognitive_retrieval_learning
        .get()
        .cloned()
        .ok_or(Error::Binding("typed retrieval owner not configured"))?;
    tokio::task::spawn_blocking(move || {
        let query = input.query()?;
        let (assignment, append) = input.committed()?;
        sink.with_readonly_writer(|writer| {
            let view = writer
                .current_retrieval_assignment(
                    query.ledger_binding(),
                    query.record_id(),
                    protocol::digest(&append.event_digest)?,
                )
                .map_err(|_| Error::Binding("typed retrieval assignment not current"))?;
            let row = view.record();
            if row.sequence.get() != append.sequence
                || row.chain_digest.to_string() != append.chain_digest
                || view.assignment().episode_id != *query.episode_id()
                || projection::assignment(view.assignment()) != *assignment
            {
                return Err(Error::Binding(
                    "typed retrieval original assignment differs",
                ));
            }
            let witness = view.witness();
            Ok((
                row.predecessor_chain_digest,
                RetrievalWitnessV2 {
                    sequence: witness.anchor.sequence,
                    chain_digest: witness.anchor.chain_digest.to_string(),
                    segment: witness.segment.map(|segment| segment as u64),
                    sealed: witness.sealed,
                },
            ))
        })
        .map_err(|_| Error::Binding("typed retrieval owner unavailable"))?
    })
    .await
    .map_err(|_| Error::Binding("typed retrieval owner read task"))?
}
