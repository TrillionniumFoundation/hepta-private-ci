//! Process-local whole-pool commit interlock for uncertain checkpoint outcomes.
//!
//! This is not an independently retained recovery witness. Production recovery
//! must still obtain its current cut and publisher-generation fence from the
//! protected host. There is deliberately no method to reopen this generation.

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
                "cognitive owner generation is fenced after uncertain checkpoint publication"
                    .to_string(),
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

    /// Must be created while the original BEGIN IMMEDIATE transaction is held.
    /// That transaction proves no concurrent commit has already passed its
    /// hook. On drop, the atomic fence is installed before the caller can drop
    /// the transaction; all subsequently admitted commits then roll back.
    pub(crate) fn checkpoint_attempt(&self) -> CheckpointAttempt {
        self.transition_attempt()
    }

    /// Dirty invalidation also fences on uncertain/drop outcomes, even before
    /// a write transaction exists. Unlike publication, it cannot introduce a
    /// Current claim; its late completion only invalidates a recovery witness.
    pub(crate) fn transition_attempt(&self) -> CheckpointAttempt {
        CheckpointAttempt {
            gate: self.clone(),
            acknowledged: false,
        }
    }
}

pub(crate) struct CheckpointAttempt {
    gate: CognitiveCommitGate,
    acknowledged: bool,
}

impl CheckpointAttempt {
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
