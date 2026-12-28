//! Physical write completion shared by the original caller and final drain.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tokio::sync::Notify;
use tokio::sync::oneshot;

#[derive(Debug, Default)]
struct WriteState {
    pending: AtomicUsize,
    failed: AtomicBool,
    changed: Notify,
}

/// Tracks all admitted writes for one connection without retaining per-write
/// receivers or spawning acknowledgement relay tasks.
#[derive(Debug, Default)]
pub struct OutgoingWriteTracker {
    state: Arc<WriteState>,
}

impl OutgoingWriteTracker {
    /// Retain the caller's original acknowledgement until the transport either
    /// completes this write or drops it. Queue admission is not completion.
    pub fn track(&self, requested: Option<oneshot::Sender<()>>) -> OutgoingWriteCompletion {
        self.state.pending.fetch_add(/*val*/ 1, Ordering::AcqRel);
        OutgoingWriteCompletion {
            requested,
            tracked: Some(Arc::clone(&self.state)),
        }
    }

    /// Wait for every tracked write to settle. The caller must stop admitting
    /// new writes before using this as its final drain barrier. Any dropped
    /// write makes the result false, even if a later write succeeds.
    pub async fn wait_for_all_writes(&self) -> bool {
        loop {
            let changed = self.state.changed.notified();
            tokio::pin!(changed);
            changed.as_mut().enable();
            if self.state.pending.load(Ordering::Acquire) == 0 {
                return !self.state.failed.load(Ordering::Acquire);
            }
            changed.await;
        }
    }
}

/// A completion owned by the actual queued write. Only the transport that has
/// completed its write/flush may send it. Sending notifies the original caller
/// and drain observer synchronously; dropping it reports an incomplete write.
#[derive(Debug)]
pub struct OutgoingWriteCompletion {
    requested: Option<oneshot::Sender<()>>,
    tracked: Option<Arc<WriteState>>,
}

enum WriteOutcome {
    Written,
    Dropped,
}

/// The original caller stopped waiting; the physical write still completed.
#[derive(Debug)]
pub struct WriteAcknowledgementClosed;

impl std::fmt::Display for WriteAcknowledgementClosed {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("original write acknowledgement receiver closed")
    }
}

impl std::error::Error for WriteAcknowledgementClosed {}

impl OutgoingWriteCompletion {
    /// Preserve the original caller's send result. A caller that stopped
    /// waiting does not turn a successfully completed physical write into a
    /// failed drain observation.
    pub fn send(mut self, value: ()) -> Result<(), WriteAcknowledgementClosed> {
        let result = match self.requested.take() {
            Some(requested) => requested
                .send(value)
                .map_err(|()| WriteAcknowledgementClosed),
            None => Ok(()),
        };
        self.finish(WriteOutcome::Written);
        result
    }

    fn finish(&mut self, outcome: WriteOutcome) {
        let Some(state) = self.tracked.take() else {
            return;
        };
        if matches!(outcome, WriteOutcome::Dropped) {
            state.failed.store(/*val*/ true, Ordering::Release);
        }
        if state.pending.fetch_sub(/*val*/ 1, Ordering::AcqRel) == 1 {
            state.changed.notify_waiters();
        }
    }
}

impl From<oneshot::Sender<()>> for OutgoingWriteCompletion {
    fn from(requested: oneshot::Sender<()>) -> Self {
        Self {
            requested: Some(requested),
            tracked: None,
        }
    }
}

impl Drop for OutgoingWriteCompletion {
    fn drop(&mut self) {
        self.finish(WriteOutcome::Dropped);
    }
}

#[cfg(test)]
#[path = "write_completion_tests.rs"]
mod tests;
