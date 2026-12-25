//! Permanent process-local commit fence for one original pool generation.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use tokio::sync::Notify;

use super::CognitiveStoreError;

#[derive(Clone)]
pub(crate) struct CognitiveCommitGate(Arc<GateState>);

struct GateState {
    allowed: AtomicBool,
    closing: AtomicBool,
    pending: AtomicUsize,
    drained: Notify,
}

impl Default for CognitiveCommitGate {
    fn default() -> Self {
        Self(Arc::new(GateState {
            allowed: AtomicBool::new(/*v*/ true),
            closing: AtomicBool::new(/*v*/ false),
            pending: AtomicUsize::new(/*v*/ 0),
            drained: Notify::new(),
        }))
    }
}

impl CognitiveCommitGate {
    pub(crate) fn for_read_only_view() -> Self {
        let gate = Self::default();
        gate.0.allowed.store(/*val*/ false, Ordering::SeqCst);
        gate
    }

    pub(crate) fn commit_allowed(&self) -> bool {
        self.0.allowed.load(Ordering::SeqCst)
    }

    pub(crate) fn require_open(&self) -> Result<(), CognitiveStoreError> {
        if !self.commit_allowed() {
            return Err(CognitiveStoreError::Unavailable(
                "cognitive pool is not admitted for guarded writes".to_string(),
            ));
        }
        Ok(())
    }

    pub(super) fn transition_attempt(&self) -> TransactionAttempt {
        TransactionAttempt {
            gate: self.clone(),
            acknowledged: false,
        }
    }

    pub(super) fn track_task(&self) -> OwnedWriteTask {
        self.0.pending.fetch_add(/*val*/ 1, Ordering::SeqCst);
        OwnedWriteTask(Arc::clone(&self.0))
    }

    pub(super) fn track_acquisition(&self) -> Result<OwnedWriteTask, sqlx::Error> {
        // Register before checking closing: close either sees this task or this
        // task observes closing and cannot start an acquisition.
        let task = self.track_task();
        if self.0.closing.load(Ordering::SeqCst) {
            return Err(sqlx::Error::PoolClosed);
        }
        Ok(task)
    }

    pub(super) async fn close_owned_tasks(&self) {
        self.0.closing.store(/*val*/ true, Ordering::SeqCst);
        loop {
            let drained = self.0.drained.notified();
            tokio::pin!(drained);
            drained.as_mut().enable();
            if self.0.pending.load(Ordering::SeqCst) == 0 {
                return;
            }
            drained.await;
        }
    }

    #[cfg(all(
        feature = "hia-native",
        feature = "sqlite-error-capture",
        target_os = "linux",
        target_arch = "x86_64",
        target_env = "gnu"
    ))]
    pub(crate) async fn retire_owned_tasks(&self) {
        // Retirement is permanent for this generation. Existing transactions
        // may settle, but no new guarded write may join the retiring pool.
        self.0.allowed.store(/*val*/ false, Ordering::SeqCst);
        self.close_owned_tasks().await;
    }
}

pub(super) struct OwnedWriteTask(Arc<GateState>);

impl Drop for OwnedWriteTask {
    fn drop(&mut self) {
        if self.0.pending.fetch_sub(/*val*/ 1, Ordering::SeqCst) == 1 {
            self.0.drained.notify_waiters();
        }
    }
}

pub(super) struct TransactionAttempt {
    gate: CognitiveCommitGate,
    acknowledged: bool,
}

impl TransactionAttempt {
    /// Release after settlement ACK or confirmed no-transaction acquisition.
    pub(super) fn acknowledge(mut self) {
        self.acknowledged = true;
    }
}

impl Drop for TransactionAttempt {
    fn drop(&mut self) {
        if !self.acknowledged {
            self.gate.0.allowed.store(/*val*/ false, Ordering::SeqCst);
        }
    }
}
