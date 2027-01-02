//! One owner's checkpoint serialization, independent of ordinary read polling.

use super::CognitiveStore;
use super::CognitiveStoreError;
use super::unavailable;
use sqlx::Sqlite;
use sqlx::Transaction;

impl CognitiveStore {
    pub(crate) async fn begin_checkpoint_barrier(
        &self,
    ) -> Result<Transaction<'static, Sqlite>, CognitiveStoreError> {
        if let Some(barrier) = &self.checkpoint_barrier {
            return barrier.begin().await.map_err(unavailable);
        }
        if self.commit_gate.is_managed() {
            // A managed owner with no serialization capability must never
            // continue writing after it failed to acknowledge its whole cut.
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

impl CognitiveStore {
    /// Run the streaming cut only inside the existing managed read barrier.
    /// No ordinary writable-pool fallback or raw connection is exposed.
    pub(crate) async fn with_owned_checkpoint_barrier<F, T>(
        &self,
        action: F,
    ) -> Result<codex_state::SqliteReadBarrierCompletion<T>, CognitiveStoreError>
    where
        F: for<'a, 'c> FnOnce(
                &'a mut Transaction<'c, Sqlite>,
            ) -> std::pin::Pin<
                Box<dyn std::future::Future<Output = T> + Send + 'a>,
            > + Send,
        T: Send,
    {
        self.commit_gate.require_open()?;
        if let Some(barrier) = &self.checkpoint_barrier {
            let barrier: &codex_state::SqliteReadBarrier = barrier;
            return Ok(barrier.with_owned_transaction(action).await);
        }
        drop(self.commit_gate.transition_attempt());
        Err(CognitiveStoreError::Unavailable(
            "managed streaming owner has no checkpoint serialization connection".to_owned(),
        ))
    }
}
