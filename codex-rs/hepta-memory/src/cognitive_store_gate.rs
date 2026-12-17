//! Process-local commit interlock shared by every clone of one store pool.
//!
//! Unknown transaction settlement or protected publication permanently fences
//! this pool generation. An explicit protected binding additionally requires a
//! durable Dirty ACK before commits. Neither permission supplies recovery authority;
//! an independent Current witness remains mandatory. There is no reset method.

use std::sync::Arc;
use std::sync::atomic::AtomicU8;
use std::sync::atomic::Ordering;

use sqlx::Sqlite;
use sqlx::Transaction;

use super::CognitiveStore;
use super::CognitiveStoreError;
use super::unavailable;

const FENCED: u8 = 1;
const MANAGED: u8 = 2;
const DIRTY_PERMISSION: u8 = 4;

#[derive(Clone)]
pub(crate) struct CognitiveCommitGate(Arc<GateState>);

struct GateState {
    // The hook observes one state, never a fence from before an ACK paired
    // with Dirty permission from after it. FENCED is an irreversible bit.
    state: AtomicU8,
}

impl Default for CognitiveCommitGate {
    fn default() -> Self {
        Self(Arc::new(GateState {
            state: AtomicU8::new(DIRTY_PERMISSION),
        }))
    }
}

impl CognitiveCommitGate {
    /// Exact pool generation, including its installed commit hook and fence.
    pub(crate) fn shares_generation(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0)
    }

    /// A read-only adapter did not install this gate on its borrowed pool.
    /// It can keep using read APIs, but must never enter guarded writes.
    pub(crate) fn for_read_only_view() -> Self {
        let gate = Self::default();
        gate.fence();
        gate
    }

    pub(crate) fn is_fenced(&self) -> bool {
        self.0.state.load(Ordering::SeqCst) & FENCED != 0
    }

    pub(crate) fn is_managed(&self) -> bool {
        self.0.state.load(Ordering::SeqCst) & MANAGED != 0
    }

    pub(crate) fn manage_commits(&self) {
        let _ = self
            .0
            .state
            .fetch_update(Ordering::SeqCst, Ordering::SeqCst, |state| {
                Some((state | MANAGED) & !DIRTY_PERMISSION)
            });
    }

    pub(crate) fn close_commits(&self) {
        self.0.state.fetch_and(!DIRTY_PERMISSION, Ordering::SeqCst);
    }

    /// Only the bound coordinator calls this after validating an exact durable
    /// Dirty ACK. A late ACK cannot change a permanently fenced state.
    pub(crate) fn allow_dirty_commits(&self) {
        let _ = self
            .0
            .state
            .fetch_update(Ordering::SeqCst, Ordering::SeqCst, |state| {
                (state & FENCED == 0).then_some(state | DIRTY_PERMISSION)
            });
    }

    pub(crate) fn commit_allowed(&self) -> bool {
        let state = self.0.state.load(Ordering::SeqCst);
        state & (FENCED | DIRTY_PERMISSION) == DIRTY_PERMISSION
    }

    pub(crate) fn require_open(&self) -> Result<(), CognitiveStoreError> {
        if self.is_fenced() {
            return Err(CognitiveStoreError::Unavailable(
                "cognitive pool is not admitted for guarded writes".to_string(),
            ));
        }
        Ok(())
    }

    fn fence(&self) {
        let _ = self
            .0
            .state
            .fetch_update(Ordering::SeqCst, Ordering::SeqCst, |state| {
                Some((state | FENCED) & !DIRTY_PERMISSION)
            });
    }

    /// The guard must outlive transaction acquisition, then be moved after the
    /// transaction binding so it drops before a queued rollback and owner permit.
    pub(crate) fn transition_attempt(&self) -> TransactionAttempt {
        TransactionAttempt {
            gate: self.clone(),
            acknowledged: false,
        }
    }

    /// Publication holds the actual SQLite writer lock. On drop this guard
    /// fences before that lock is released. Dirty invalidation also uses this
    /// guard before checkout: it may invalidate Current, never publish a new cut.
    /// Protocol ACK is distinct from SQLite transaction-settlement ACK.
    pub(crate) fn checkpoint_attempt(&self) -> CheckpointAttempt {
        CheckpointAttempt {
            gate: self.clone(),
            acknowledged: false,
        }
    }
}

pub(crate) struct TransactionAttempt {
    gate: CognitiveCommitGate,
    acknowledged: bool,
}

impl TransactionAttempt {
    /// Only call after SQLite has acknowledged commit or rollback completion.
    pub(crate) fn acknowledge(mut self) {
        self.acknowledged = true;
    }
}

impl Drop for TransactionAttempt {
    fn drop(&mut self) {
        if !self.acknowledged {
            self.gate.fence();
        }
    }
}

pub(crate) struct CheckpointAttempt {
    gate: CognitiveCommitGate,
    acknowledged: bool,
}

impl CheckpointAttempt {
    /// Only call after the exact protected protocol ACK and final live checks.
    pub(crate) fn acknowledge(mut self) {
        self.acknowledged = true;
    }
}

impl Drop for CheckpointAttempt {
    fn drop(&mut self) {
        if !self.acknowledged {
            self.gate.fence();
        }
    }
}

impl CognitiveStore {
    /// Refresh protected Dirty only after taking the actual SQLite writer lock.
    /// Checkout may have waited behind publication of a newer Current cut.
    pub(crate) async fn begin_write_transaction(
        &self,
    ) -> Result<Transaction<'static, Sqlite>, CognitiveStoreError> {
        self.commit_gate.require_open()?;
        let transaction = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(unavailable)?;
        if let Some(publication) = &self.bound_publication {
            publication.begin_writes().await.map_err(unavailable)?;
        } else if self.commit_gate.is_managed() {
            drop(self.commit_gate.checkpoint_attempt());
            return Err(CognitiveStoreError::Unavailable(
                "managed writer has no bound checkpoint coordinator".to_string(),
            ));
        }
        self.commit_gate.require_open()?;
        Ok(transaction)
    }

    pub(crate) async fn begin_checkpoint_barrier(
        &self,
    ) -> Result<Transaction<'static, Sqlite>, CognitiveStoreError> {
        if let Some(barrier) = &self.checkpoint_barrier {
            return barrier.begin().await.map_err(unavailable);
        }
        if self.commit_gate.is_managed() {
            drop(self.commit_gate.checkpoint_attempt());
            return Err(CognitiveStoreError::Unavailable(
                "managed owner has no checkpoint serialization connection".to_string(),
            ));
        }
        self.pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(unavailable)
    }
}
