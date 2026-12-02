//! Opt-in real Agentd ownership of a witnessed Observe -> action-head Decide.
//! Admission is persisted before numerical work. Unknown attempts stay pending;
//! retained results are replayed without querying a newer Cell or running a head.

use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitAdvanceV2;
use codex_hepta_automation::TaskFlowError;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use crate::AgentdCellEvidenceErrorV1;
use crate::AgentdCellEvidenceHandleV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;
use crate::cell_circuit_evidence::CellCircuitEvidenceErrorV1;
use crate::cell_circuit_plan::CellCircuitObserveRequestV1;
use crate::cell_circuit_plan::CellCircuitRoutePlanV1;

#[path = "cell_circuit_execution.rs"]
mod execution;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCircuitAdvanceRequestV1 {
    pub run_id: String,
    pub activation_id: u32,
    pub fence: TaskFlowFence,
    /// Required only for Observe; its digest is the activation's frozen input.
    pub observation: Option<CellCircuitObserveRequestV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellCircuitAdvanceResultV1 {
    Advanced(CircuitAdvanceV2),
    /// No retained computation result is available. Never authorizes redispatch.
    Pending {
        request_digest: Sha256Digest,
    },
    /// Original evidence is retained, but the numerical owner's dispatch is
    /// unresolved. This is neither a completed activation nor a known NoGain.
    RecordedIndeterminate {
        request_digest: Sha256Digest,
        response_digest: Sha256Digest,
    },
    /// Source observation failed; the original bounded failure is retained.
    RecordedFailure {
        response_digest: Sha256Digest,
    },
}

#[derive(Debug, thiserror::Error)]
pub enum CellCircuitErrorV1 {
    #[error("Cell Circuit owner is not ready")]
    NotReady,
    #[error("Cell Circuit queue is full")]
    Busy,
    #[error("Cell Circuit owner is closed")]
    Closed,
    #[error("Cell Circuit admission acknowledgement is unresolved; only readback is permitted")]
    AdmissionUnknown,
    #[error("Cell Circuit: {0}")]
    Invalid(&'static str),
    #[error("Cell Circuit evidence: {0}")]
    Evidence(#[from] CellCircuitEvidenceErrorV1),
    #[error("Cell Circuit store: {0}")]
    Store(#[from] TaskFlowError),
    #[error("Cell Circuit host: {0}")]
    Host(#[from] AgentdError),
}

pub struct AgentdCellCircuitBootstrapV1 {
    identity: AgentdIdentity,
    source: AgentdCellEvidenceHandleV1,
    port: Box<dyn CellActionHeadPortV1 + Send>,
    plan: CellCircuitRoutePlanV1,
    receiver: mpsc::Receiver<Query>,
    /// Keep the only live result until its exact durable write is acknowledged.
    /// A different request must never overwrite the numerical owner's readback.
    retained: Option<RetainedResult>,
    /// Also blocks dispatch if encoding failed after the actual owner call.
    unretained_attempt: bool,
    uncertain_admission: Option<UncertainAdmission>,
}

#[derive(Clone)]
pub struct AgentdCellCircuitHandleV1 {
    sender: mpsc::Sender<Query>,
}

struct Query {
    request: CellCircuitAdvanceRequestV1,
    mode: AdvanceMode,
    response: oneshot::Sender<Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1>>,
}

#[derive(Clone, Copy)]
enum AdvanceMode {
    FreshClaim,
    Readback,
}

struct UncertainAdmission {
    run_id: String,
    activation_id: u32,
    request_digest: Sha256Digest,
}

struct RetainedResult {
    run_id: String,
    activation_id: u32,
    request_digest: Sha256Digest,
    response_bytes: Vec<u8>,
}

impl AgentdCellCircuitBootstrapV1 {
    /// The host supplies an admitted source owner and a concrete cold action
    /// head. This does not authenticate source/model enrollment or grant effects.
    pub fn new<D: SharedEncoderDriver + Send + 'static>(
        identity: &AgentdIdentity,
        source: AgentdCellEvidenceHandleV1,
        port: FrozenCellActionHeadV1<D>,
        plan: CellCircuitRoutePlanV1,
        capacity: usize,
    ) -> Result<(Self, AgentdCellCircuitHandleV1), CellCircuitErrorV1> {
        if !(1..=64).contains(&capacity)
            || identity.spawn_generation == 0
            || plan.source_scope.agent_id.as_str() != identity.agent_id.as_str()
        {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit host identity/capacity",
            ));
        }
        plan.policy_digest(port.binding())?;
        let (sender, receiver) = mpsc::channel(capacity);
        Ok((
            Self {
                identity: identity.clone(),
                source,
                port: Box::new(port),
                plan,
                receiver,
                retained: None,
                unretained_attempt: false,
                uncertain_admission: None,
            },
            AgentdCellCircuitHandleV1 { sender },
        ))
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if &self.identity != identity {
            return Err(AgentdError::Invalid(
                "Cell Circuit host identity/generation".into(),
            ));
        }
        Ok(())
    }

    pub(crate) async fn run(
        mut self,
        state: Arc<AgentdState>,
        store: AutomationStore,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        self.require_identity(state.identity())?;
        if store.owner_agent_id() != &self.identity.agent_id {
            return Err(AgentdError::Invalid("Cell Circuit Automation owner".into()));
        }
        loop {
            let query = tokio::select! {
                biased;
                _ = cancellation.cancelled() => return self.finish(&store).await,
                query = self.receiver.recv() => query,
            };
            let Some(query) = query else {
                cancellation.cancelled().await;
                return self.finish(&store).await;
            };
            // The caller disappearing does not cancel an already admitted call
            // or discard its original outcome before durable retention.
            let result = self
                .advance(&state, &store, &cancellation, query.request, query.mode)
                .await;
            let _ = query.response.send(result);
        }
    }

    async fn flush_retained(&mut self, store: &AutomationStore) -> Result<(), CellCircuitErrorV1> {
        if let Some(result) = self.retained.as_ref() {
            store
                .record_circuit_computation_result_v2(
                    &result.run_id,
                    result.activation_id,
                    &result.request_digest,
                    &result.response_bytes,
                    now_ms()?,
                )
                .await?;
            self.retained = None;
            self.unretained_attempt = false;
        }
        Ok(())
    }

    async fn finish(&mut self, store: &AutomationStore) -> Result<(), AgentdError> {
        self.flush_retained(store).await.map_err(|_| {
            AgentdError::Protocol(
                "Cell Circuit shutdown could not confirm its retained original result".into(),
            )
        })?;
        if self.unretained_attempt || self.uncertain_admission.is_some() {
            return Err(AgentdError::Protocol(
                "Cell Circuit shutdown retains an unresolved admitted operation".into(),
            ));
        }
        Ok(())
    }
}

impl AgentdCellCircuitHandleV1 {
    /// Advance only a caller-claimed Observe/Decide activation under its fence.
    /// Calls use the host's current clock and admission state, not caller time.
    pub async fn advance(
        &self,
        request: CellCircuitAdvanceRequestV1,
    ) -> Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1> {
        self.enqueue(request, AdvanceMode::FreshClaim).await
    }

    /// Recover an original computation without a new admission or owner call.
    /// An absent record remains pending, including after an uncertain write.
    pub async fn reconcile(
        &self,
        request: CellCircuitAdvanceRequestV1,
    ) -> Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1> {
        self.enqueue(request, AdvanceMode::Readback).await
    }

    async fn enqueue(
        &self,
        request: CellCircuitAdvanceRequestV1,
        mode: AdvanceMode,
    ) -> Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1> {
        if request.activation_id == 0
            || request.fence.generation == 0
            || [
                &request.run_id,
                &request.fence.owner_id,
                &request.fence.fencing_token,
            ]
            .into_iter()
            .any(|value| value.is_empty() || value.len() > 256 || value.contains('\0'))
        {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit queued request bounds",
            ));
        }
        if let Some(source) = &request.observation {
            source.to_bytes()?;
        }
        let (response, receiver) = oneshot::channel();
        self.sender
            .try_send(Query {
                request,
                mode,
                response,
            })
            .map_err(|error| match error {
                mpsc::error::TrySendError::Full(_) => CellCircuitErrorV1::Busy,
                mpsc::error::TrySendError::Closed(_) => CellCircuitErrorV1::Closed,
            })?;
        receiver.await.map_err(|_| CellCircuitErrorV1::Closed)?
    }
}

fn require_ready(
    state: &AgentdState,
    cancellation: &CancellationToken,
) -> Result<(), CellCircuitErrorV1> {
    if cancellation.is_cancelled() || !state.automation_admission_ready()? {
        return Err(CellCircuitErrorV1::NotReady);
    }
    Ok(())
}

fn now_ms() -> Result<u64, CellCircuitErrorV1> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit host clock"))?;
    u64::try_from(elapsed.as_millis())
        .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit host clock overflow"))
}

fn observation_failure(error: AgentdCellEvidenceErrorV1) -> &'static str {
    match error {
        AgentdCellEvidenceErrorV1::Busy => "source_busy",
        AgentdCellEvidenceErrorV1::Closed => "source_closed",
        AgentdCellEvidenceErrorV1::NotReady => "source_not_ready",
        AgentdCellEvidenceErrorV1::Owner(_) => "source_owner_refused",
        AgentdCellEvidenceErrorV1::Host(_) => "source_host_refused",
    }
}
