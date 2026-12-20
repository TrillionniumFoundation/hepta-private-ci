//! Permanent process-local commit fence for one original pool generation.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use super::CognitiveStoreError;

#[derive(Clone)]
pub(crate) struct CognitiveCommitGate(Arc<AtomicBool>);

impl Default for CognitiveCommitGate {
    fn default() -> Self {
        Self(Arc::new(AtomicBool::new(/*v*/ true)))
    }
}

impl CognitiveCommitGate {
    pub(crate) fn for_read_only_view() -> Self {
        Self(Arc::new(AtomicBool::new(/*v*/ false)))
    }

    pub(crate) fn commit_allowed(&self) -> bool {
        self.0.load(Ordering::SeqCst)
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
}

pub(super) struct TransactionAttempt {
    gate: CognitiveCommitGate,
    acknowledged: bool,
}

impl TransactionAttempt {
    /// SQLite must acknowledge commit or rollback before this owner is released.
    pub(super) fn acknowledge(mut self) {
        self.acknowledged = true;
    }
}

impl Drop for TransactionAttempt {
    fn drop(&mut self) {
        if !self.acknowledged {
            self.gate.0.store(/*val*/ false, Ordering::SeqCst);
        }
    }
}
