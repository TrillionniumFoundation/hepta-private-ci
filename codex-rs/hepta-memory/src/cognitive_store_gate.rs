//! Process-local whole-pool fence for uncertain native transaction settlement.
//!
//! This is not an independently retained recovery witness. Reopening a writer
//! still requires the original recovery and authority checks. A fenced owner
//! generation cannot be reopened through this gate.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use super::CognitiveStoreError;

#[derive(Clone, Default)]
pub(crate) struct CognitiveCommitGate(Arc<AtomicBool>);

impl CognitiveCommitGate {
    pub(crate) fn commit_allowed(&self) -> bool {
        !self.0.load(Ordering::SeqCst)
    }

    pub(crate) fn require_open(&self) -> Result<(), CognitiveStoreError> {
        if !self.commit_allowed() {
            return Err(CognitiveStoreError::Unavailable(
                "cognitive owner generation is fenced after uncertain transaction settlement"
                    .to_string(),
            ));
        }
        Ok(())
    }

    pub(crate) fn transition_attempt(&self) -> TransactionSettlement {
        TransactionSettlement {
            gate: self.clone(),
            acknowledged: false,
        }
    }
}

pub(crate) struct TransactionSettlement {
    gate: CognitiveCommitGate,
    acknowledged: bool,
}

impl TransactionSettlement {
    pub(crate) fn acknowledge(mut self) {
        self.acknowledged = true;
    }
}

impl Drop for TransactionSettlement {
    fn drop(&mut self) {
        if !self.acknowledged {
            self.gate.0.store(/*val*/ true, Ordering::SeqCst);
        }
    }
}
