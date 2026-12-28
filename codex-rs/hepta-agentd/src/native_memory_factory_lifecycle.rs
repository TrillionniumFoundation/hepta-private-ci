//! Required task ownership for dynamic native Memory enrollment and cells.
//! RuntimeTasks retains this one future; it retains every child JoinHandle.
//! Acknowledgement additionally requires each owner's journal to be reconciled.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use tokio::sync::mpsc;
use tokio::task::JoinSet;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::native_memory::lifecycle::NativeMemoryLifecycle;
use crate::native_memory::lifecycle::WorkPermit;
use crate::native_memory_types::NativeMemoryError;

type OwnerFuture = Pin<Box<dyn Future<Output = Result<(), AgentdError>> + Send + 'static>>;

// This is an explicit factory resource bound, not an admission or authority grant.
const MAX_REGISTERED_OWNERS: usize = 128;

/// Required factory child with its original bounded worker and journal owner.
/// Implementations report drained work and reconciliation separately; neither
/// cancellation nor a completed queue substitutes for a joined owner receipt.
pub(crate) trait ManagedNativeMemoryOwner: Send + Sync {
    fn lifecycle(&self) -> &NativeMemoryLifecycle;
    fn is_reconciled(&self) -> bool;
    fn require_reconciled(&self) -> Result<(), AgentdError>;
}

struct FactoryState {
    closing: bool,
    owners: Vec<Arc<dyn ManagedNativeMemoryOwner>>,
}

pub(crate) struct NativeMemoryFactoryLifecycle {
    enrollment: NativeMemoryLifecycle,
    cancellation: CancellationToken,
    state: Mutex<FactoryState>,
    sender: mpsc::Sender<OwnerFuture>,
    receiver: Mutex<Option<mpsc::Receiver<OwnerFuture>>>,
    acknowledged: AtomicBool,
}

impl NativeMemoryFactoryLifecycle {
    pub(crate) fn new(cancellation: CancellationToken) -> Arc<Self> {
        let (sender, receiver) = mpsc::channel(/*buffer*/ MAX_REGISTERED_OWNERS);
        Arc::new(Self {
            enrollment: NativeMemoryLifecycle::new(cancellation.child_token()),
            cancellation,
            state: Mutex::new(FactoryState {
                closing: false,
                owners: Vec::new(),
            }),
            sender,
            receiver: Mutex::new(Some(receiver)),
            acknowledged: AtomicBool::new(/*v*/ false),
        })
    }

    pub(crate) fn acquire_enrollment(&self) -> Result<WorkPermit, NativeMemoryError> {
        self.enrollment.acquire()
    }

    pub(crate) fn submit_enrollment<F>(
        &self,
        permit: WorkPermit,
        future: F,
    ) -> Result<(), NativeMemoryError>
    where
        F: Future<Output = Result<(), AgentdError>> + Send + 'static,
    {
        self.enrollment.submit(permit, future)
    }

    pub(crate) fn register_owner(
        &self,
        owner: Arc<dyn ManagedNativeMemoryOwner>,
    ) -> Result<(), NativeMemoryError> {
        let mut state = self.state.lock().map_err(|_| {
            NativeMemoryError::Rejected("native Memory factory state poisoned".to_string())
        })?;
        if state.closing || self.cancellation.is_cancelled() {
            return Err(NativeMemoryError::Rejected(
                "native Memory factory is draining".to_string(),
            ));
        }
        if state.owners.len() >= MAX_REGISTERED_OWNERS {
            return Err(NativeMemoryError::Rejected(
                "native Memory factory owner limit reached".to_string(),
            ));
        }
        // Reserve before attaching the worker. No external caller owns the
        // future, and dropping even an unpolled future cancels the cell.
        let slot = self.sender.try_reserve().map_err(|_| {
            NativeMemoryError::Rejected("native Memory factory worker queue closed".to_string())
        })?;
        let worker = owner
            .lifecycle()
            .prepare_worker(self.cancellation.clone())
            .map_err(|error| NativeMemoryError::Rejected(error.to_string()))?;
        state.owners.push(owner);
        slot.send(worker);
        Ok(())
    }

    pub(crate) fn begin_drain(&self) {
        self.enrollment.begin_drain();
        match self.state.lock() {
            Ok(mut state) => {
                state.closing = true;
                for owner in &state.owners {
                    owner.lifecycle().begin_drain();
                }
            }
            Err(_) => self.cancellation.cancel(),
        }
    }

    pub(crate) fn begin_shutdown(&self) {
        self.begin_drain();
        self.cancellation.cancel();
        self.enrollment.begin_shutdown();
    }

    pub(crate) fn is_drained(&self) -> bool {
        if !self.enrollment.is_drained() {
            return false;
        }
        let Ok(state) = self.state.lock() else {
            return false;
        };
        state.closing
            && state
                .owners
                .iter()
                .all(|owner| owner.lifecycle().is_drained() && owner.is_reconciled())
    }

    fn require_child_acknowledgements(&self) -> Result<(), AgentdError> {
        self.enrollment.require_shutdown_acknowledged()?;
        let state = self.state.lock().map_err(|_| {
            AgentdError::Protocol("native Memory factory state poisoned".to_string())
        })?;
        if !state.closing {
            return Err(AgentdError::Protocol(
                "native Memory factory admission is still open".to_string(),
            ));
        }
        for owner in &state.owners {
            owner.lifecycle().require_shutdown_acknowledged()?;
            owner.require_reconciled()?;
        }
        Ok(())
    }

    pub(crate) fn require_shutdown_acknowledged(&self) -> Result<(), AgentdError> {
        if self.acknowledged.load(Ordering::SeqCst) && self.is_drained() {
            self.require_child_acknowledgements()
        } else {
            self.begin_shutdown();
            Err(AgentdError::Protocol(
                "native Memory factory did not acknowledge joined and reconciled shutdown"
                    .to_string(),
            ))
        }
    }

    pub(crate) fn prepare_worker(
        self: &Arc<Self>,
        host_cancellation: CancellationToken,
    ) -> Result<OwnerFuture, AgentdError> {
        if host_cancellation.is_cancelled() || self.cancellation.is_cancelled() {
            self.begin_shutdown();
            return Err(AgentdError::Protocol(
                "native Memory factory is closed".to_string(),
            ));
        }
        let mut receiver = self
            .receiver
            .lock()
            .map_err(|_| AgentdError::Protocol("native Memory factory queue poisoned".to_string()))?
            .take()
            .ok_or_else(|| {
                AgentdError::Protocol("native Memory factory worker already attached".to_string())
            })?;
        let enrollment = self.enrollment.prepare_worker(self.cancellation.clone())?;
        let factory = Arc::clone(self);
        let lifetime = factory.cancellation.clone().drop_guard();
        Ok(Box::pin(async move {
            let _lifetime = lifetime;
            let mut children = JoinSet::new();
            children.spawn(enrollment);
            let mut receiving = true;
            let mut stopping = false;
            let mut failure: Option<String> = None;
            loop {
                if !stopping
                    && (host_cancellation.is_cancelled() || factory.cancellation.is_cancelled())
                {
                    if !host_cancellation.is_cancelled() {
                        failure =
                            Some("native Memory factory closed before host shutdown".to_string());
                        host_cancellation.cancel();
                    }
                    stopping = true;
                    factory.begin_shutdown();
                    receiver.close();
                }
                if stopping && !receiving && children.is_empty() {
                    if let Some(message) = failure {
                        return Err(AgentdError::Protocol(message));
                    }
                    factory.require_child_acknowledgements()?;
                    if !factory.is_drained() {
                        return Err(AgentdError::Protocol(
                            "native Memory factory retains unresolved work".to_string(),
                        ));
                    }
                    factory.acknowledged.store(/*val*/ true, Ordering::SeqCst);
                    return Ok(());
                }
                tokio::select! {
                    biased;
                    () = host_cancellation.cancelled(), if !stopping => {
                        stopping = true;
                        factory.begin_shutdown();
                        receiver.close();
                    }
                    () = factory.cancellation.cancelled(), if !stopping => {
                        // Wake RuntimeTasks so its bounded shutdown starts even
                        // when an owned child cannot confirm a terminal state.
                        host_cancellation.cancel();
                        stopping = true;
                        failure.get_or_insert_with(|| {
                            "native Memory factory closed before host shutdown".to_string()
                        });
                        factory.begin_shutdown();
                        receiver.close();
                    }
                    worker = receiver.recv(), if receiving => {
                        match worker {
                            Some(worker) => { children.spawn(worker); }
                            None => {
                                receiving = false;
                                if !stopping {
                                    failure.get_or_insert_with(|| {
                                        "native Memory factory worker queue closed unexpectedly".to_string()
                                    });
                                    host_cancellation.cancel();
                                    stopping = true;
                                    factory.begin_shutdown();
                                    receiver.close();
                                }
                            }
                        }
                    }
                    joined = children.join_next(), if !children.is_empty() => {
                        match joined {
                            Some(Ok(Ok(()))) if stopping => {}
                            Some(Ok(Ok(()))) => {
                                failure.get_or_insert_with(|| {
                                    "required native Memory child ended before shutdown".to_string()
                                });
                            }
                            Some(Ok(Err(error))) => {
                                failure.get_or_insert_with(|| error.to_string());
                            }
                            Some(Err(error)) => {
                                failure.get_or_insert_with(|| {
                                    format!("native Memory child did not join normally: {error}")
                                });
                            }
                            None => {
                                failure.get_or_insert_with(|| {
                                    "native Memory child join state was lost".to_string()
                                });
                            }
                        }
                        if failure.is_some() {
                            host_cancellation.cancel();
                            stopping = true;
                            factory.begin_shutdown();
                            receiver.close();
                        }
                    }
                }
            }
        }))
    }
}

#[cfg(test)]
#[path = "native_memory_factory_lifecycle_tests.rs"]
mod tests;
