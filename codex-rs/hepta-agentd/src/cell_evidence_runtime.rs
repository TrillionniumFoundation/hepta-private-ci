//! Opt-in ownership of an already admitted Cell journal in the real Agentd host.
//! Queries observe Cell evidence; they do not create a producer or effect rights.

use std::sync::Arc;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::CellWitnessedCheckpointV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;

type Export =
    dyn Fn(&StableId, Digest32) -> Result<CellWitnessedCheckpointV1, CellExecutionError> + Send;

/// The caller transfers its concrete, independently witnessed owner. It must
/// already have admitted the definition, principal and scope. This constructor
/// checks ownership correspondence; it does not authenticate those admissions.
/// There is no default owner, standalone-process descriptor or training writer.
pub struct AgentdCellEvidenceBootstrapV1 {
    identity: AgentdIdentity,
    export: Box<Export>,
    receiver: mpsc::Receiver<Query>,
}

/// A process-local route to one fixed scope. Copies carry no journal state.
#[derive(Clone)]
pub struct AgentdCellEvidenceHandleV1 {
    sender: mpsc::Sender<Query>,
}

struct Query {
    operation_id: StableId,
    semantic_request_digest: Digest32,
    response: oneshot::Sender<Result<CellWitnessedCheckpointV1, AgentdCellEvidenceErrorV1>>,
}

#[derive(Debug, thiserror::Error)]
pub enum AgentdCellEvidenceErrorV1 {
    #[error("Cell evidence queue is full")]
    Busy,
    #[error("Cell evidence owner is closed")]
    Closed,
    #[error("Cell evidence owner is not ready")]
    NotReady,
    #[error("Cell owner: {0}")]
    Owner(#[from] CellExecutionError),
    #[error("Agentd owner: {0}")]
    Host(#[from] AgentdError),
}

impl AgentdCellEvidenceBootstrapV1 {
    pub fn new<W: AnchorWitnessStore + Send + 'static>(
        identity: &AgentdIdentity,
        scope: CellScopeV1,
        owner: CellOwnerJournalV1<W>,
        capacity: usize,
    ) -> Result<(Self, AgentdCellEvidenceHandleV1), AgentdCellEvidenceErrorV1> {
        if !(1..=64).contains(&capacity)
            || identity.spawn_generation == 0
            || scope.agent_id.as_str() != identity.agent_id.as_str()
        {
            return Err(AgentdError::Invalid("Cell evidence identity or capacity".into()).into());
        }
        owner.snapshot(&scope)?;
        let (sender, receiver) = mpsc::channel(capacity);
        Ok((
            Self {
                identity: identity.clone(),
                export: Box::new(move |operation, digest| {
                    owner.witnessed_checkpoint(&scope, operation, digest)
                }),
                receiver,
            },
            AgentdCellEvidenceHandleV1 { sender },
        ))
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if self.identity != *identity {
            return Err(AgentdError::Invalid(
                "Cell evidence host identity/generation".into(),
            ));
        }
        Ok(())
    }

    pub(crate) async fn run(
        mut self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        self.require_identity(state.identity())?;
        loop {
            let query = tokio::select! {
                biased;
                _ = cancellation.cancelled() => return Ok(()),
                query = self.receiver.recv() => query,
            };
            let Some(query) = query else {
                cancellation.cancelled().await;
                return Ok(());
            };
            let result = (|| {
                Self::require_ready(&state, &cancellation)?;
                let evidence = (self.export)(&query.operation_id, query.semantic_request_digest)?;
                Self::require_ready(&state, &cancellation)?;
                Ok(evidence)
            })();
            let _ = query.response.send(result);
        }
    }

    fn require_ready(
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<(), AgentdCellEvidenceErrorV1> {
        if cancellation.is_cancelled() || !state.automation_admission_ready()? {
            return Err(AgentdCellEvidenceErrorV1::NotReady);
        }
        Ok(())
    }
}

impl AgentdCellEvidenceHandleV1 {
    /// Re-read the actual owner at service time, with host admission checked on
    /// both sides. The Cell witness read and host checks are separate observation
    /// points; the reply is not a signature or a continuing freshness guarantee.
    pub async fn query(
        &self,
        operation_id: StableId,
        semantic_request_digest: Digest32,
    ) -> Result<CellWitnessedCheckpointV1, AgentdCellEvidenceErrorV1> {
        let (response, receiver) = oneshot::channel();
        self.sender
            .try_send(Query {
                operation_id,
                semantic_request_digest,
                response,
            })
            .map_err(|error| match error {
                mpsc::error::TrySendError::Full(_) => AgentdCellEvidenceErrorV1::Busy,
                mpsc::error::TrySendError::Closed(_) => AgentdCellEvidenceErrorV1::Closed,
            })?;
        receiver
            .await
            .map_err(|_| AgentdCellEvidenceErrorV1::Closed)?
    }
}
