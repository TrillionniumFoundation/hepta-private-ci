//! Strict full-capacity retirement of one existing SQLx pool.
//!
//! No ordinary acquire/health-check may replace a connection invisibly here.
//! This path captures the original five idle connections with try_acquire,
//! stops new admission, and preserves every explicit close Result. A pool that
//! cannot supply the complete capacity does not receive a native handoff.
//! The independent physical provider ledger must also have no outstanding
//! handles. Capturing five slots alone cannot prove absence of escaped or
//! historically unresolved connections.

use std::fmt;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::task::Context;
use std::task::Poll;
use std::time::Duration;

use super::super::DurableWriterLock;
use super::OwnerFences;
use super::RetiredDatabase;
use super::UnopenedFences;
use crate::CognitiveStore;

const ORIGINAL_POOL_CAPACITY: u32 = 5;
const MAXIMUM_WAIT: Duration = Duration::from_secs(/*secs*/ 30);
const MAXIMUM_CAPTURE_POLLS: u32 = 3_000;
const CAPTURE_POLL_INTERVAL: Duration = Duration::from_millis(/*millis*/ 10);

/// A whole-retirement budget; individual closes cannot restart this clock.
#[derive(Clone, Copy, Debug)]
pub(in crate::production_writer) struct RetirementBudget {
    pub maximum_wait: Duration,
    pub maximum_capture_polls: u32,
}

impl RetirementBudget {
    pub(super) fn original(store: &CognitiveStore) -> Self {
        Self {
            maximum_wait: store.pool.options().get_acquire_timeout().min(MAXIMUM_WAIT),
            maximum_capture_polls: MAXIMUM_CAPTURE_POLLS,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(in crate::production_writer) enum RetirementStage {
    Created,
    DrainingOwnedTasks,
    Capturing,
    Closing { index: usize },
    PoolCompletion,
    Ready,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(in crate::production_writer) enum Refusal {
    WrongDatabaseGuard,
    UnsupportedCapacity { actual: u32 },
    InvalidBudget,
    PoolAlreadyClosing,
    CaptureBudgetExhausted,
    CloseFailed,
    TimedOut,
    AlreadyConsumed,
    ProviderAdmission,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(in crate::production_writer) enum RetirementOutcome {
    Pending,
    Ready,
    Refused(Refusal),
    Cancelled,
    Unwound,
}

/// Arc preserves the original SQLx Error object, not a formatted replacement.
#[derive(Debug)]
pub(in crate::production_writer) struct CloseObservation {
    pub index: usize,
    pub result: Arc<Result<(), sqlx::Error>>,
}

#[derive(Debug)]
pub(in crate::production_writer) struct RetirementProgress {
    pub stage: RetirementStage,
    pub outcome: RetirementOutcome,
    pub scope_verified: bool,
    pub capacity: u32,
    pub capture_polls: u32,
    pub captured: usize,
    pub closes: Vec<CloseObservation>,
    pub pool_close_started: bool,
    pub pool_close_returned: bool,
    pub guard_retained: bool,
}

#[derive(Clone)]
pub(in crate::production_writer) struct RetirementObserver(Arc<Mutex<RetirementProgress>>);

impl RetirementObserver {
    pub(in crate::production_writer) fn inspect<T>(
        &self,
        inspect: impl FnOnce(&RetirementProgress) -> T,
    ) -> T {
        let progress = self
            .0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        inspect(&progress)
    }

    fn update(&self, update: impl FnOnce(&mut RetirementProgress)) {
        let mut progress = self
            .0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        update(&mut progress);
    }
}

impl fmt::Debug for RetirementObserver {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.inspect(|progress| fmt::Debug::fmt(progress, formatter))
    }
}

#[derive(Debug)]
pub(in crate::production_writer) struct RetirementFailure {
    pub reason: Refusal,
    pub observer: RetirementObserver,
    first_close_error: Option<Arc<Result<(), sqlx::Error>>>,
}

impl RetirementFailure {
    fn new(reason: Refusal, observer: RetirementObserver) -> Self {
        let first_close_error = observer.inspect(|progress| {
            progress
                .closes
                .iter()
                .find(|close| close.result.is_err())
                .map(|close| Arc::clone(&close.result))
        });
        Self {
            reason,
            observer,
            first_close_error,
        }
    }
}

impl fmt::Display for RetirementFailure {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            formatter,
            "SQLite owner retirement refused: {:?}",
            self.reason
        )
    }
}

impl std::error::Error for RetirementFailure {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self.first_close_error.as_deref() {
            Some(Err(error)) => Some(error),
            Some(Ok(())) | None => None,
        }
    }
}

struct GuardHold {
    guard: Option<OwnerFences>,
    observer: RetirementObserver,
}

impl Drop for GuardHold {
    fn drop(&mut self) {
        if let Some(guard) = self.guard.take() {
            self.observer.update(|progress| {
                progress.guard_retained = true;
                if progress.outcome == RetirementOutcome::Pending {
                    progress.outcome = if std::thread::panicking() {
                        RetirementOutcome::Unwound
                    } else {
                        RetirementOutcome::Cancelled
                    };
                }
            });
            // A dropped close future has no result. Keep the original writer
            // and recovery fences even if SQLx starts background handle close.
            std::mem::forget(guard);
        }
    }
}

type RetirementFuture<'store> =
    Pin<Box<dyn Future<Output = Result<RetiredDatabase, RetirementFailure>> + Send + 'store>>;

pub(in crate::production_writer) struct Retirement<'store> {
    future: Option<RetirementFuture<'store>>,
    observer: RetirementObserver,
}

impl Retirement<'_> {
    pub(in crate::production_writer) fn observer(&self) -> RetirementObserver {
        self.observer.clone()
    }
}

impl Future for Retirement<'_> {
    type Output = Result<RetiredDatabase, RetirementFailure>;

    fn poll(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Self::Output> {
        let Some(future) = self.future.as_mut() else {
            return Poll::Ready(Err(RetirementFailure::new(
                Refusal::AlreadyConsumed,
                self.observer.clone(),
            )));
        };
        let result = match future.as_mut().poll(context) {
            Poll::Pending => return Poll::Pending,
            Poll::Ready(result) => result,
        };
        self.future.take();
        Poll::Ready(result)
    }
}

pub(super) fn start<'store>(
    store: &'store CognitiveStore,
    guard: Arc<DurableWriterLock>,
    budget: RetirementBudget,
) -> Retirement<'store> {
    let capacity = store.pool.options().get_max_connections();
    let observer = RetirementObserver(Arc::new(Mutex::new(RetirementProgress {
        stage: RetirementStage::Created,
        outcome: RetirementOutcome::Pending,
        scope_verified: false,
        capacity,
        capture_polls: 0,
        captured: 0,
        closes: Vec::new(),
        pool_close_started: false,
        pool_close_returned: false,
        guard_retained: false,
    })));
    let mut refusal = if !guard.covers_database(store.path()) {
        Some(Refusal::WrongDatabaseGuard)
    } else if capacity != ORIGINAL_POOL_CAPACITY {
        Some(Refusal::UnsupportedCapacity { actual: capacity })
    } else if budget.maximum_wait.is_zero()
        || budget.maximum_wait > MAXIMUM_WAIT
        || budget.maximum_wait > store.pool.options().get_acquire_timeout()
        || budget.maximum_capture_polls < ORIGINAL_POOL_CAPACITY
        || budget.maximum_capture_polls > MAXIMUM_CAPTURE_POLLS
    {
        Some(Refusal::InvalidBudget)
    } else {
        None
    };
    let provider = if refusal.is_none() {
        match store
            .provider
            .as_ref()
            .map(crate::cognitive_store::provider::SqliteProvider::reserve_native)
        {
            Some(Ok(admission)) => Some(admission),
            Some(Err(_)) | None => {
                refusal = Some(Refusal::ProviderAdmission);
                None
            }
        }
    } else {
        None
    };
    // The actual guard is protected even if the returned future is never polled.
    let mut hold = GuardHold {
        guard: Some(OwnerFences {
            writer: guard,
            _store: store.clone(),
            provider,
        }),
        observer: observer.clone(),
    };
    let progress = observer.clone();
    let future = async move {
        let result = if let Some(reason) = refusal {
            Err(reason)
        } else {
            progress.update(|state| state.scope_verified = true);
            match tokio::time::timeout(budget.maximum_wait, async {
                close_captured(store, &progress, budget).await?;
                hold.guard
                    .as_mut()
                    .and_then(|guard| guard.provider.as_mut())
                    .ok_or(Refusal::ProviderAdmission)?
                    .admit_after_closes()
                    .map_err(|_| Refusal::ProviderAdmission)
            })
            .await
            {
                Ok(result) => result,
                Err(_) => Err(Refusal::TimedOut),
            }
        };
        match result {
            Ok(()) => {
                progress.update(|state| {
                    state.stage = RetirementStage::Ready;
                    state.outcome = RetirementOutcome::Ready;
                });
                Ok(RetiredDatabase {
                    path: store.path().to_owned(),
                    guard: UnopenedFences(Some(hold.guard.take().unwrap_or_else(|| {
                        std::panic::panic_any(
                            "guard retained until all original closes returned".to_owned(),
                        )
                    }))),
                    retirement: progress,
                })
            }
            Err(reason) => {
                progress.update(|state| state.outcome = RetirementOutcome::Refused(reason));
                Err(RetirementFailure::new(reason, progress))
            }
        }
    };
    Retirement {
        future: Some(Box::pin(future)),
        observer,
    }
}

async fn close_captured(
    store: &CognitiveStore,
    observer: &RetirementObserver,
    budget: RetirementBudget,
) -> Result<(), Refusal> {
    observer.update(|state| state.stage = RetirementStage::DrainingOwnedTasks);
    store.commit_gate.retire_owned_tasks().await;
    let mut owned = Vec::with_capacity(ORIGINAL_POOL_CAPACITY as usize);
    observer.update(|state| state.stage = RetirementStage::Capturing);
    for attempt in 0..budget.maximum_capture_polls {
        // This is a negative refusal only; a false flag never proves quiescence.
        if store.pool.is_closed() {
            return Err(Refusal::PoolAlreadyClosing);
        }
        observer.update(|state| state.capture_polls = attempt + 1);
        if let Some(connection) = store.pool.try_acquire() {
            // try_acquire deliberately does not test connection health. An
            // already-failed worker must reach its original close() result;
            // replacing it here would lose that failure and its ownership.
            owned.push(connection);
            observer.update(|state| state.captured = owned.len());
            if owned.len() == ORIGINAL_POOL_CAPACITY as usize {
                break;
            }
        } else {
            // No ordinary acquire, hidden health check, replacement or new
            // connection is allowed. Both the count and total wait are bounded.
            tokio::time::sleep(CAPTURE_POLL_INTERVAL).await;
        }
    }
    if owned.len() != ORIGINAL_POOL_CAPACITY as usize {
        return Err(Refusal::CaptureBudgetExhausted);
    }

    // All original capacity permits are held by these actual connections.
    // close() marks the pool closed synchronously. Do not await its semaphore
    // acquisition until the explicitly owned connections have been closed.
    let pool_closed = store.pool.close();
    observer.update(|state| state.pool_close_started = true);
    for (index, connection) in owned.into_iter().enumerate() {
        observer.update(|state| state.stage = RetirementStage::Closing { index });
        let result = connection.close().await;
        observer.update(|state| {
            state.closes.push(CloseObservation {
                index,
                result: Arc::new(result),
            })
        });
    }
    observer.update(|state| state.stage = RetirementStage::PoolCompletion);
    pool_closed.await;
    observer.update(|state| state.pool_close_returned = true);
    // A transaction checked out before retirement can finish while capture
    // waits. Its physical connection returning is not its owner task's ACK.
    store.commit_gate.retire_owned_tasks().await;
    if observer.inspect(|state| state.closes.iter().any(|close| close.result.is_err())) {
        Err(Refusal::CloseFailed)
    } else {
        Ok(())
    }
}

#[cfg(test)]
#[path = "production_sqlite_owner_retirement_tests.rs"]
mod tests;
