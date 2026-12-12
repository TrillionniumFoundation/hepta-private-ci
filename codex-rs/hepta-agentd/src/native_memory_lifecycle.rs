//! One bounded invocation queue owned by the existing Agentd task host.
//! A closed queue is not a drain receipt: acknowledgement requires all permits
//! and execution futures to settle, and is checked again after host shutdown.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use tokio::sync::Notify;
use tokio::sync::OwnedSemaphorePermit;
use tokio::sync::Semaphore;
use tokio::sync::mpsc;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::native_memory_types::NativeMemoryError;

type WorkFuture = Pin<Box<dyn Future<Output = Result<(), AgentdError>> + Send + 'static>>;

struct Work {
    future: WorkFuture,
    permit: WorkPermit,
}

struct LifecycleState {
    capacity: Arc<Semaphore>,
    cancellation: CancellationToken,
    changed: Notify,
    attached: AtomicBool,
    unresolved: AtomicBool,
    acknowledged: AtomicBool,
}

impl LifecycleState {
    fn stop(&self) {
        self.capacity.close();
        self.cancellation.cancel();
    }
}

pub(crate) struct NativeMemoryLifecycle {
    state: Arc<LifecycleState>,
    sender: mpsc::Sender<Work>,
    receiver: Mutex<Option<mpsc::Receiver<Work>>>,
}

pub(super) struct WorkPermit {
    permit: Option<OwnedSemaphorePermit>,
    state: Arc<LifecycleState>,
    in_flight: bool,
}

impl WorkPermit {
    pub(super) fn begin_admission(&mut self) {
        self.in_flight = true;
    }

    pub(super) fn completed(&mut self) {
        self.in_flight = false;
    }
}

impl Drop for WorkPermit {
    fn drop(&mut self) {
        if self.in_flight {
            self.state.unresolved.store(/*val*/ true, Ordering::SeqCst);
            self.state.stop();
        }
        // Release before waking the owner: a wake while the permit is still
        // held could otherwise leave an empty queue waiting forever.
        drop(self.permit.take());
        self.state.changed.notify_one();
    }
}

impl NativeMemoryLifecycle {
    pub(super) fn new(cancellation: CancellationToken) -> Self {
        let (sender, receiver) = mpsc::channel(/*buffer*/ 1);
        Self {
            state: Arc::new(LifecycleState {
                capacity: Arc::new(Semaphore::new(/*permits*/ 1)),
                cancellation,
                changed: Notify::new(),
                attached: AtomicBool::new(/*v*/ false),
                unresolved: AtomicBool::new(/*v*/ false),
                acknowledged: AtomicBool::new(/*v*/ false),
            }),
            sender,
            receiver: Mutex::new(Some(receiver)),
        }
    }

    pub(super) fn acquire(&self) -> Result<WorkPermit, NativeMemoryError> {
        if !self.state.attached.load(Ordering::SeqCst) || self.state.cancellation.is_cancelled() {
            return Err(NativeMemoryError::Rejected(
                "native owner is not serving".to_string(),
            ));
        }
        let permit = Arc::clone(&self.state.capacity)
            .try_acquire_owned()
            .map_err(|_| {
                NativeMemoryError::Rejected("native reader busy or draining".to_string())
            })?;
        Ok(WorkPermit {
            permit: Some(permit),
            state: Arc::clone(&self.state),
            in_flight: false,
        })
    }

    pub(super) fn submit<F>(&self, permit: WorkPermit, future: F) -> Result<(), NativeMemoryError>
    where
        F: Future<Output = Result<(), AgentdError>> + Send + 'static,
    {
        self.sender
            .try_send(Work {
                future: Box::pin(future),
                permit,
            })
            .map_err(|_| {
                NativeMemoryError::Rejected(
                    "native owner stopped before dispatch; admission is not replayed".to_string(),
                )
            })
    }

    pub(crate) fn begin_drain(&self) {
        self.state.capacity.close();
    }

    pub(crate) fn begin_shutdown(&self) {
        self.state.stop();
    }

    pub(crate) fn is_drained(&self) -> bool {
        self.state.capacity.is_closed()
            && self.state.capacity.available_permits() == 1
            && !self.state.unresolved.load(Ordering::SeqCst)
    }

    pub(crate) fn require_shutdown_acknowledged(&self) -> Result<(), AgentdError> {
        if self.state.acknowledged.load(Ordering::SeqCst) && self.is_drained() {
            Ok(())
        } else {
            self.begin_shutdown();
            Err(AgentdError::Protocol(
                "native Memory owner did not acknowledge joined shutdown; owner reconciliation is required"
                    .to_string(),
            ))
        }
    }

    pub(crate) fn prepare_worker(
        &self,
        host_cancellation: CancellationToken,
    ) -> Result<WorkFuture, AgentdError> {
        if self.state.cancellation.is_cancelled() || self.state.capacity.is_closed() {
            return Err(AgentdError::Protocol(
                "native Memory owner is closed".to_string(),
            ));
        }
        let mut receiver = self
            .receiver
            .lock()
            .map_err(|_| AgentdError::Protocol("native Memory queue poisoned".to_string()))?
            .take()
            .ok_or_else(|| {
                AgentdError::Protocol("native Memory worker already attached".to_string())
            })?;
        let state = Arc::clone(&self.state);
        state.attached.store(/*val*/ true, Ordering::SeqCst);
        // Construct this before returning the future so even an unpolled
        // startup future cancels the owner when dropped.
        let lifetime = state.cancellation.clone().drop_guard();
        Ok(Box::pin(async move {
            let _lifetime = lifetime;
            loop {
                if host_cancellation.is_cancelled() || state.cancellation.is_cancelled() {
                    state.stop();
                    receiver.close();
                    while let Some(mut work) = receiver.recv().await {
                        let result = work.future.await;
                        if result.is_ok() {
                            work.permit.completed();
                        }
                        result?;
                    }
                    loop {
                        let changed = state.changed.notified();
                        if state.capacity.available_permits() == 1 {
                            break;
                        }
                        changed.await;
                    }
                    if state.unresolved.load(Ordering::SeqCst) {
                        return Err(AgentdError::Protocol(
                            "native Memory work stopped without a terminal owner outcome"
                                .to_string(),
                        ));
                    }
                    // A graceful drain may finish before the host stop. Do not
                    // turn it into an unexpected required-service exit.
                    host_cancellation.cancelled().await;
                    state.acknowledged.store(/*val*/ true, Ordering::SeqCst);
                    return Ok(());
                }
                let mut work = tokio::select! {
                    biased;
                    () = host_cancellation.cancelled() => {
                        state.stop();
                        continue;
                    }
                    () = state.cancellation.cancelled() => continue,
                    work = receiver.recv() => work.ok_or_else(|| {
                        AgentdError::Protocol("native Memory queue closed unexpectedly".to_string())
                    })?,
                };
                let result = tokio::select! {
                    biased;
                    () = host_cancellation.cancelled() => {
                        state.stop();
                        work.future.await
                    }
                    () = state.cancellation.cancelled() => work.future.await,
                    result = &mut work.future => result,
                };
                if result.is_ok() {
                    work.permit.completed();
                }
                result?;
            }
        }))
    }
}

#[cfg(test)]
#[path = "native_memory_lifecycle_tests.rs"]
mod tests;
