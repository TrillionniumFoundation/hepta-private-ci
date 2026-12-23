//! Embedding drain state and cancellation ownership for App Server tasks.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

/// Embedding-owned graceful drain control for one App Server lifetime.
///
/// The original server future acknowledges drained only after its clean
/// processor exit and all owned runtime tasks have joined. Completion records
/// that same final owner settlement explicitly. Requests, aborts and zero turns
/// alone never produce either acknowledgement.
#[derive(Clone)]
pub struct AppServerDrainHandle {
    request: CancellationToken,
    running_turns: Arc<AtomicUsize>,
    drained: Arc<AtomicBool>,
    completed: Arc<AtomicBool>,
}

impl AppServerDrainHandle {
    pub fn new() -> Self {
        Self {
            request: CancellationToken::new(),
            running_turns: Arc::new(AtomicUsize::new(/*v*/ 0)),
            drained: Arc::new(AtomicBool::new(/*v*/ false)),
            completed: Arc::new(AtomicBool::new(/*v*/ false)),
        }
    }

    pub fn request_drain(&self) {
        // Repeated polls cannot erase completion of this one-shot lifetime.
        self.request.cancel();
    }

    /// Compare the backing drain owner, never matching counter values.
    /// Keep the atomics private to the original App Server lifecycle module.
    pub(super) fn same_owner_identity(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.running_turns, &other.running_turns)
            && Arc::ptr_eq(&self.drained, &other.drained)
    }

    pub fn running_turns(&self) -> usize {
        self.running_turns.load(Ordering::Acquire)
    }

    pub fn drained(&self) -> bool {
        self.drained.load(Ordering::Acquire)
    }

    /// True only after the original server future joined its owned tasks.
    /// Cancellation, a drain acknowledgement, or abort requests are insufficient.
    pub fn completed(&self) -> bool {
        self.completed.load(Ordering::Acquire)
    }

    pub(super) async fn wait_requested(&self) {
        self.request.cancelled().await;
    }

    pub(super) fn observe_running_turns(&self, running_turns: usize) {
        self.running_turns.store(running_turns, Ordering::Release);
    }

    pub(super) fn mark_drained(&self) {
        self.running_turns.store(/*val*/ 0, Ordering::Release);
        self.drained.store(/*val*/ true, Ordering::Release);
    }

    pub(super) fn mark_completed(&self) {
        self.completed.store(/*val*/ true, Ordering::Release);
    }
}

impl Default for AppServerDrainHandle {
    fn default() -> Self {
        Self::new()
    }
}

/// Own even handles appended by the existing stdio transport constructor.
/// Drop requests abort; it deliberately issues no completion acknowledgement.
#[derive(Default)]
pub(super) struct OwnedTransportTasks(pub(super) Vec<JoinHandle<()>>);

impl Drop for OwnedTransportTasks {
    fn drop(&mut self) {
        for task in &self.0 {
            task.abort();
        }
    }
}

#[cfg(test)]
#[path = "runtime_lifecycle_tests.rs"]
mod tests;
