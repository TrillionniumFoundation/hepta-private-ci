//! Process-local commit interlock shared by every clone of one store pool.
//!
//! Unknown transaction settlement permanently fences this pool generation.
//! This is not a persistent Current witness or a protected Dirty acknowledgement;
//! independent recovery authority remains required. There is no reset method.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use sqlx::Sqlite;
use sqlx::Transaction;

use super::CognitiveStore;
use super::CognitiveStoreError;
use super::unavailable;

#[derive(Clone, Default)]
pub(crate) struct CognitiveCommitGate(Arc<AtomicBool>);

impl CognitiveCommitGate {
    /// A read-only adapter did not install this gate on its borrowed pool.
    /// It can keep using read APIs, but must never enter guarded writes.
    pub(crate) fn for_read_only_view() -> Self {
        Self(Arc::new(AtomicBool::new(/*v*/ true)))
    }

    pub(crate) fn commit_allowed(&self) -> bool {
        !self.0.load(Ordering::SeqCst)
    }

    pub(crate) fn require_open(&self) -> Result<(), CognitiveStoreError> {
        if !self.commit_allowed() {
            return Err(CognitiveStoreError::Unavailable(
                "cognitive pool is not admitted for guarded writes".to_string(),
            ));
        }
        Ok(())
    }

    /// The guard must outlive transaction acquisition, then be moved after the
    /// transaction binding so it drops before a queued rollback and owner permit.
    pub(crate) fn transition_attempt(&self) -> TransactionAttempt {
        TransactionAttempt {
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
            self.gate.0.store(/*val*/ true, Ordering::SeqCst);
        }
    }
}

impl CognitiveStore {
    pub(crate) async fn begin_write_transaction(
        &self,
    ) -> Result<Transaction<'static, Sqlite>, CognitiveStoreError> {
        self.commit_gate.require_open()?;
        let transaction = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(unavailable)?;
        self.commit_gate.require_open()?;
        Ok(transaction)
    }
}
