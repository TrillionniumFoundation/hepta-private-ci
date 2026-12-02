//! Opt-in owner for fixed ordered heads and separately fenced Circuit members.

use std::sync::Arc;

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitAdvanceV2;
use codex_hepta_automation::CircuitSharedComputationTicketV2;
use codex_hepta_automation::TaskFlowError;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_neuron::CellActionHeadBatchAttemptV1;
use codex_hepta_neuron::CellActionHeadBatchBindingV1;
use codex_hepta_neuron::CellActionHeadBatchRequestV1;
use codex_hepta_neuron::FrozenCellActionHeadBatchV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_types::Digest32;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use crate::AgentdCellEvidenceHandleV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;
use crate::CellCircuitAdvanceRequestV1;
use crate::CellCircuitAdvanceResultV1;
use crate::CellCircuitErrorV1;
use crate::CellCircuitRoutePlanV1;
use crate::cell_circuit_runtime::now_ms;
use crate::cell_circuit_runtime::require_ready;
use crate::cell_circuit_shared_plan::plans_digest;
use crate::cell_circuit_shared_plan::validate_queued;

#[path = "cell_circuit_shared_execution.rs"]
mod execution;
#[path = "cell_circuit_shared_observe.rs"]
mod observe;

/// Only a concrete cold batch is installed by the constructor; this private
/// erasure does not permit callers to supply fabricated numerical receipts.
trait SharedPort: Send {
    fn binding(&self) -> &CellActionHeadBatchBindingV1;
    fn execute(&mut self, request: &CellActionHeadBatchRequestV1) -> CellActionHeadBatchAttemptV1;
}
impl<D: SharedEncoderDriver + Send> SharedPort for FrozenCellActionHeadBatchV1<D> {
    fn binding(&self) -> &CellActionHeadBatchBindingV1 {
        self.binding()
    }
    fn execute(&mut self, request: &CellActionHeadBatchRequestV1) -> CellActionHeadBatchAttemptV1 {
        self.execute(request)
    }
}

pub struct AgentdSharedCellCircuitBootstrapV1 {
    identity: AgentdIdentity,
    source: AgentdCellEvidenceHandleV1,
    port: Box<dyn SharedPort>,
    plans: Vec<CellCircuitRoutePlanV1>,
    policy_digest: Digest32,
    receiver: mpsc::Receiver<Query>,
    retained: Option<Retained>,
    uncertain: Option<Uncertain>,
    unresolved_dispatch: Option<Sha256Digest>,
}

#[derive(Clone)]
pub struct AgentdSharedCellCircuitHandleV1 {
    sender: mpsc::Sender<Query>,
}

#[derive(Debug)]
pub enum CellCircuitSharedAdvanceResultV1 {
    Pending {
        shared_work_digest: Sha256Digest,
    },
    RecordedIndeterminate {
        shared_work_digest: Sha256Digest,
        response_digest: Sha256Digest,
    },
    Advanced {
        shared_work_digest: Sha256Digest,
        response_digest: Sha256Digest,
        /// Each adoption independently uses its own current fence. A refusal
        /// neither reruns the shared work nor discards other members' results.
        members: Vec<Result<CircuitAdvanceV2, CellCircuitErrorV1>>,
    },
}

#[derive(Clone, Copy)]
enum Mode {
    Fresh,
    Readback,
}

enum Query {
    Observe {
        member: usize,
        request: CellCircuitAdvanceRequestV1,
        mode: Mode,
        response: oneshot::Sender<Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1>>,
    },
    Shared {
        requests: Vec<CellCircuitAdvanceRequestV1>,
        mode: Mode,
        response: oneshot::Sender<Result<CellCircuitSharedAdvanceResultV1, CellCircuitErrorV1>>,
    },
}

enum Retained {
    Observe {
        run_id: String,
        activation_id: u32,
        request_digest: Sha256Digest,
        bytes: Option<Vec<u8>>,
    },
    Shared {
        ticket: CircuitSharedComputationTicketV2,
        bytes: Option<Vec<u8>>,
    },
}
enum Uncertain {
    Observe {
        run_id: String,
        activation_id: u32,
        request_digest: Sha256Digest,
    },
    Shared(Sha256Digest),
}

impl AgentdSharedCellCircuitBootstrapV1 {
    pub fn new<D: SharedEncoderDriver + Send + 'static>(
        identity: &AgentdIdentity,
        source: AgentdCellEvidenceHandleV1,
        port: FrozenCellActionHeadBatchV1<D>,
        plans: Vec<CellCircuitRoutePlanV1>,
        capacity: usize,
    ) -> Result<(Self, AgentdSharedCellCircuitHandleV1), CellCircuitErrorV1> {
        if !(1..=64).contains(&capacity)
            || identity.spawn_generation == 0
            || port.binding().source.scope.agent_id.as_str() != identity.agent_id.as_str()
            || port.last_attempt().is_some()
        {
            return Err(CellCircuitErrorV1::Invalid(
                "shared Circuit owner identity/capacity",
            ));
        }
        let policy_digest = plans_digest(port.binding(), &plans)?;
        let (sender, receiver) = mpsc::channel(capacity);
        Ok((
            Self {
                identity: identity.clone(),
                source,
                port: Box::new(port),
                plans,
                policy_digest,
                receiver,
                retained: None,
                uncertain: None,
                unresolved_dispatch: None,
            },
            AgentdSharedCellCircuitHandleV1 { sender },
        ))
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if &self.identity != identity {
            return Err(AgentdError::Invalid(
                "shared Circuit host identity/generation".into(),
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
            return Err(AgentdError::Invalid(
                "shared Circuit Automation owner".into(),
            ));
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
            match query {
                Query::Observe {
                    member,
                    request,
                    mode,
                    response,
                } => {
                    let result = self
                        .observe(&state, &store, &cancellation, member, request, mode)
                        .await;
                    let _ = response.send(result);
                }
                Query::Shared {
                    requests,
                    mode,
                    response,
                } => {
                    let result = self
                        .advance_shared(&state, &store, &cancellation, requests, mode)
                        .await;
                    let _ = response.send(result);
                }
            }
        }
    }

    async fn flush_retained(&mut self, store: &AutomationStore) -> Result<(), CellCircuitErrorV1> {
        match &self.retained {
            Some(Retained::Observe {
                run_id,
                activation_id,
                request_digest,
                bytes: Some(bytes),
            }) => {
                store
                    .record_circuit_computation_result_v2(
                        run_id,
                        *activation_id,
                        request_digest,
                        bytes,
                        now_ms()?,
                    )
                    .await?;
            }
            Some(Retained::Shared {
                ticket,
                bytes: Some(bytes),
            }) => {
                store
                    .record_shared_circuit_computation_result_v2(ticket, bytes, now_ms()?)
                    .await?;
            }
            Some(_) => {
                return Err(CellCircuitErrorV1::Invalid(
                    "shared owner original result remains unretained",
                ));
            }
            None => return Ok(()),
        }
        self.retained = None;
        Ok(())
    }

    async fn reconcile_uncertain(
        &mut self,
        store: &AutomationStore,
    ) -> Result<bool, CellCircuitErrorV1> {
        let Some(unknown) = &self.uncertain else {
            return Ok(false);
        };
        let found = match unknown {
            Uncertain::Observe {
                run_id,
                activation_id,
                request_digest,
            } => store
                .circuit_computation_v2(run_id, *activation_id)
                .await?
                .is_some_and(|record| record.request_digest == *request_digest),
            Uncertain::Shared(work) => store.shared_circuit_computation_v2(work).await?.is_some(),
        };
        if !found {
            return Err(CellCircuitErrorV1::AdmissionUnknown);
        }
        self.uncertain = None;
        Ok(true)
    }

    async fn finish(&mut self, store: &AutomationStore) -> Result<(), AgentdError> {
        self.flush_retained(store).await.map_err(|_| {
            AgentdError::Protocol("shared Circuit result unconfirmed at shutdown".into())
        })?;
        if self.uncertain.is_some() || self.unresolved_dispatch.is_some() {
            return Err(AgentdError::Protocol(
                "shared Circuit owner remains unresolved at shutdown".into(),
            ));
        }
        Ok(())
    }
}

impl AgentdSharedCellCircuitHandleV1 {
    /// Execute only a newly committed complete group. A last-key receipt is
    /// never treated as durable history; existing rows take the readback path.
    pub async fn advance(
        &self,
        requests: Vec<CellCircuitAdvanceRequestV1>,
    ) -> Result<CellCircuitSharedAdvanceResultV1, CellCircuitErrorV1> {
        self.enqueue_shared(requests, Mode::Fresh).await
    }

    pub async fn reconcile(
        &self,
        requests: Vec<CellCircuitAdvanceRequestV1>,
    ) -> Result<CellCircuitSharedAdvanceResultV1, CellCircuitErrorV1> {
        self.enqueue_shared(requests, Mode::Readback).await
    }

    async fn enqueue_shared(
        &self,
        requests: Vec<CellCircuitAdvanceRequestV1>,
        mode: Mode,
    ) -> Result<CellCircuitSharedAdvanceResultV1, CellCircuitErrorV1> {
        if !(1..=32).contains(&requests.len()) {
            return Err(CellCircuitErrorV1::Invalid("shared Circuit queue count"));
        }
        for request in &requests {
            validate_queued(request)?;
        }
        let (response, receiver) = oneshot::channel();
        self.sender
            .try_send(Query::Shared {
                requests,
                mode,
                response,
            })
            .map_err(|e| match e {
                mpsc::error::TrySendError::Full(_) => CellCircuitErrorV1::Busy,
                mpsc::error::TrySendError::Closed(_) => CellCircuitErrorV1::Closed,
            })?;
        receiver.await.map_err(|_| CellCircuitErrorV1::Closed)?
    }

    /// Query this member's exact source through the real evidence owner; no head runs.
    pub async fn observe(
        &self,
        member: usize,
        request: CellCircuitAdvanceRequestV1,
    ) -> Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1> {
        self.enqueue_observe(member, request, Mode::Fresh).await
    }

    pub async fn reconcile_observe(
        &self,
        member: usize,
        request: CellCircuitAdvanceRequestV1,
    ) -> Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1> {
        self.enqueue_observe(member, request, Mode::Readback).await
    }

    async fn enqueue_observe(
        &self,
        member: usize,
        request: CellCircuitAdvanceRequestV1,
        mode: Mode,
    ) -> Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1> {
        validate_queued(&request)?;
        if member >= 32 {
            return Err(CellCircuitErrorV1::Invalid("shared Circuit member index"));
        }
        let (response, receiver) = oneshot::channel();
        self.sender
            .try_send(Query::Observe {
                member,
                request,
                mode,
                response,
            })
            .map_err(|e| match e {
                mpsc::error::TrySendError::Full(_) => CellCircuitErrorV1::Busy,
                mpsc::error::TrySendError::Closed(_) => CellCircuitErrorV1::Closed,
            })?;
        receiver.await.map_err(|_| CellCircuitErrorV1::Closed)?
    }
}
