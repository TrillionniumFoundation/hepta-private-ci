//! Explicit Agentd installation of the existing Neuron owner.
//!
//! The embedding supplies a constructed runtime and a real inference-control
//! port. This module adds only a bounded in-process queue and the existing
//! RuntimeTasks lifetime. It creates no model, journal, witness or authority.
//! The original synchronous tick is checked before/after admission; cancellation
//! cannot preempt a backend while that synchronous call is running.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

use codex_hepta_neuron::{
    AnchorWitnessStore, NeuronInferenceControlPort, NeuronRuntimeError,
    NeuronRuntimeOutputV1, NeuronTickInputV1,
};
use tokio::sync::{mpsc, oneshot};
use tokio_util::sync::CancellationToken;

use super::AgentdNeuronOwner;
use crate::{AgentdError, AgentdIdentity, AgentdState};

const MAX_NEURON_RUNTIME_QUEUE: usize = 64;

#[derive(Debug)]
pub enum AgentdNeuronRuntimeErrorV1 {
    /// The original daemon task has not started, or has already stopped.
    Unavailable,
    Busy,
    NotReady,
    Host(AgentdError),
    Tick(NeuronRuntimeError),
    /// A committed output is retained as a historical fact, not a current grant.
    AdmissionChanged {
        completed: Box<NeuronRuntimeOutputV1>,
        reason: String,
    },
    /// The receiver disappeared after enqueue. Never infer that no tick ran.
    CompletionUnknown,
}

impl std::fmt::Display for AgentdNeuronRuntimeErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for AgentdNeuronRuntimeErrorV1 {}

struct TickCommand {
    input: NeuronTickInputV1,
    reply: oneshot::Sender<Result<NeuronRuntimeOutputV1, AgentdNeuronRuntimeErrorV1>>,
}

/// No model, writer or grant is carried by this cloneable handle.
#[derive(Clone)]
pub struct AgentdNeuronRuntimeHandleV1 {
    sender: mpsc::Sender<TickCommand>,
    active: Arc<AtomicBool>,
}

impl AgentdNeuronRuntimeHandleV1 {
    pub async fn tick(
        &self,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, AgentdNeuronRuntimeErrorV1> {
        if !self.active.load(Ordering::Acquire) {
            return Err(AgentdNeuronRuntimeErrorV1::Unavailable);
        }
        // Apply the original 512-feature/value/digest bounds before enqueue.
        input.semantic_digest().map_err(AgentdNeuronRuntimeErrorV1::Tick)?;
        let (reply, receive) = oneshot::channel();
        self.sender.try_send(TickCommand { input, reply }).map_err(|error| match error {
            mpsc::error::TrySendError::Full(_) => AgentdNeuronRuntimeErrorV1::Busy,
            mpsc::error::TrySendError::Closed(_) => AgentdNeuronRuntimeErrorV1::Unavailable,
        })?;
        receive.await.map_err(|_| AgentdNeuronRuntimeErrorV1::CompletionUnknown)?
    }
}

type OwnerFuture = Pin<Box<dyn Future<Output = Result<(), AgentdError>> + Send>>;
type StartOwner = Box<
    dyn FnOnce(Arc<AgentdState>, CancellationToken) -> OwnerFuture + Send,
>;

/// A one-use envelope around the original generic AgentdNeuronOwner.
/// The closure erases W/P only for AgentdConfig; it does not replace their
/// execution, persistence, selected-model validation or recovery semantics.
pub struct AgentdNeuronRuntimeBootstrapV1 {
    identity: AgentdIdentity,
    start: StartOwner,
}

impl AgentdNeuronRuntimeBootstrapV1 {
    pub fn new<W, P>(
        identity: AgentdIdentity,
        owner: AgentdNeuronOwner<W, P>,
        capacity: usize,
    ) -> Result<(Self, AgentdNeuronRuntimeHandleV1), AgentdError>
    where
        W: AnchorWitnessStore + Send + 'static,
        P: NeuronInferenceControlPort + Send + 'static,
    {
        if identity.spawn_generation == 0 || !(1..=MAX_NEURON_RUNTIME_QUEUE).contains(&capacity) {
            return Err(AgentdError::Invalid("neuron runtime generation/capacity".into()));
        }
        let (sender, receiver) = mpsc::channel(capacity);
        let active = Arc::new(AtomicBool::new(false));
        let lifetime = Arc::clone(&active);
        let start: StartOwner = Box::new(move |state, cancellation| {
            Box::pin(run_owner(owner, receiver, lifetime, state, cancellation))
        });
        Ok((Self { identity, start }, AgentdNeuronRuntimeHandleV1 { sender, active }))
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        // Scope includes the exact Agentd generation, workspace, registered
        // resources and paths. Neuron body/model generations keep their own
        // original meanings; they are never fabricated from spawn_generation.
        if &self.identity != identity {
            return Err(AgentdError::GenerationFenced("neuron runtime host identity".into()));
        }
        Ok(())
    }

    pub(crate) fn run(
        self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> OwnerFuture {
        Box::pin(async move {
            self.require_identity(state.identity())?;
            state.refresh_generation()?;
            (self.start)(state, cancellation).await
        })
    }
}

struct Active(Arc<AtomicBool>);
impl Drop for Active {
    fn drop(&mut self) {
        self.0.store(false, Ordering::Release);
    }
}

fn require_ready(
    state: &AgentdState,
    cancellation: &CancellationToken,
) -> Result<(), AgentdNeuronRuntimeErrorV1> {
    if cancellation.is_cancelled() {
        return Err(AgentdNeuronRuntimeErrorV1::NotReady);
    }
    if state.automation_admission_ready().map_err(AgentdNeuronRuntimeErrorV1::Host)? {
        Ok(())
    } else {
        Err(AgentdNeuronRuntimeErrorV1::NotReady)
    }
}

async fn run_owner<W, P>(
    mut owner: AgentdNeuronOwner<W, P>,
    mut receiver: mpsc::Receiver<TickCommand>,
    active: Arc<AtomicBool>,
    state: Arc<AgentdState>,
    cancellation: CancellationToken,
) -> Result<(), AgentdError>
where
    W: AnchorWitnessStore + Send + 'static,
    P: NeuronInferenceControlPort + Send + 'static,
{
    let _active = Active(Arc::clone(&active));
    active.store(true, Ordering::Release);
    loop {
        let command = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Ok(()),
            command = receiver.recv() => command,
        };
        let Some(command) = command else {
            // Required owner task stays alive until the original daemon stops.
            cancellation.cancelled().await;
            return Ok(());
        };
        let result = match require_ready(&state, &cancellation) {
            Err(error) => Err(error),
            Ok(()) => match owner.tick(command.input) {
                Err(error) => Err(AgentdNeuronRuntimeErrorV1::Tick(error)),
                Ok(completed) => match require_ready(&state, &cancellation) {
                    Ok(()) => Ok(completed),
                    Err(reason) => Err(AgentdNeuronRuntimeErrorV1::AdmissionChanged {
                        completed: Box::new(completed), reason: reason.to_string(),
                    }),
                },
            },
        };
        // A dropped reply never causes replay. Any durable tick/witness failure
        // remains governed by the original runtime's exact-input reconciliation.
        let _ = command.reply.send(result);
    }
}

#[cfg(all(test, unix))]
#[path = "neuron_runtime_task_tests.rs"]
mod tests;
