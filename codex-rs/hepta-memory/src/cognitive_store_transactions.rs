//! Acquire the native write boundary only while its owner generation is open.

use sqlx::Sqlite;
use sqlx::Transaction;

use super::CognitiveStore;
use super::CognitiveStoreError;
use super::unavailable;

impl CognitiveStore {
    pub(crate) async fn begin_write_transaction(
        &self,
    ) -> Result<Transaction<'_, Sqlite>, CognitiveStoreError> {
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
