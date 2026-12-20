//! Process-local commit interlock shared by every clone of one store pool.
//!
//! Unknown transaction settlement or protected publication permanently fences
//! this pool generation. An explicit protected binding additionally requires a
//! durable Dirty ACK before commits. Neither permission supplies recovery authority;
//! an independent Current witness remains mandatory. There is no reset method.

use std::sync::Arc;
use std::sync::atomic::AtomicU8;
use std::sync::atomic::Ordering;

use super::CognitiveStoreError;

const FENCED: u8 = 1;
const MANAGED: u8 = 2;
const DIRTY_PERMISSION: u8 = 4;

#[derive(Clone)]
pub(crate) struct CognitiveCommitGate(Arc<GateState>);

struct GateState {
    // The commit hook observes the fence and Dirty permission in one snapshot.
    // FENCED is irreversible for this installed pool generation.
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

    /// This adapter borrows a pool whose installed gate belongs to its owner.
    /// Its own guard remains closed, while read operations retain that pool.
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
            .try_update(Ordering::SeqCst, Ordering::SeqCst, |state| {
                Some((state | MANAGED) & !DIRTY_PERMISSION)
            });
    }

    pub(crate) fn close_commits(&self) {
        self.0.state.fetch_and(!DIRTY_PERMISSION, Ordering::SeqCst);
    }

    /// Only the shared coordinator may call this after validating an exact
    /// durable Dirty ACK. The permanent fence always takes precedence.
    pub(crate) fn allow_dirty_commits(&self) {
        let _ = self
            .0
            .state
            .try_update(Ordering::SeqCst, Ordering::SeqCst, |state| {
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
            .try_update(Ordering::SeqCst, Ordering::SeqCst, |state| {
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
