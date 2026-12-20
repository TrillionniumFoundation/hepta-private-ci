//! One cancellation owner for acquisition, mutation and SQLite settlement.

use super::CognitiveStore;
use super::CognitiveStoreError;
use super::gate::TransactionAttempt;
use super::unavailable;
use sqlx::Sqlite;
use sqlx::SqliteConnection;
use sqlx::Transaction;

pub(crate) struct CognitiveWriteTransaction {
    // Fields drop in declaration order: fence before SQLx queues rollback.
    attempt: TransactionAttempt,
    transaction: Transaction<'static, Sqlite>,
}

enum Settlement {
    Commit,
    Rollback,
}

enum WriteBegin {
    Immediate,
    Deferred,
}

impl CognitiveStore {
    pub(crate) async fn begin_write_transaction(
        &self,
    ) -> Result<CognitiveWriteTransaction, CognitiveStoreError> {
        self.begin_write_transaction_kind(WriteBegin::Immediate)
            .await
    }

    /// Preserve deferred SQLite acquisition for federation's existing writers.
    pub(crate) async fn begin_deferred_write_transaction(
        &self,
    ) -> Result<CognitiveWriteTransaction, CognitiveStoreError> {
        self.begin_write_transaction_kind(WriteBegin::Deferred)
            .await
    }

    async fn begin_write_transaction_kind(
        &self,
        begin: WriteBegin,
    ) -> Result<CognitiveWriteTransaction, CognitiveStoreError> {
        self.commit_gate.require_open()?;
        let attempt = self.commit_gate.transition_attempt();
        let mut acquisition = Box::pin(async {
            match begin {
                WriteBegin::Immediate => self.pool.begin_with("BEGIN IMMEDIATE").await,
                WriteBegin::Deferred => self.pool.begin().await,
            }
        });
        // Also fence first if the acquisition future itself is cancelled.
        let acquisition_attempt = attempt;
        let transaction = acquisition.as_mut().await.map_err(unavailable)?;
        drop(acquisition);
        let transaction = CognitiveWriteTransaction {
            attempt: acquisition_attempt,
            transaction,
        };
        self.commit_gate.require_open()?;
        Ok(transaction)
    }
}

impl CognitiveWriteTransaction {
    pub(crate) fn transaction(&mut self) -> &mut Transaction<'static, Sqlite> {
        &mut self.transaction
    }

    pub(crate) fn connection(&mut self) -> &mut SqliteConnection {
        &mut self.transaction
    }

    pub(crate) async fn commit(self) -> Result<(), sqlx::Error> {
        self.settle(Settlement::Commit).await
    }

    pub(crate) async fn rollback(self) -> Result<(), sqlx::Error> {
        self.settle(Settlement::Rollback).await
    }

    /// Return a domain result only after SQLite confirms its commit or rollback.
    pub(crate) async fn finish<T, E>(self, result: Result<T, E>) -> Result<T, E>
    where
        E: From<CognitiveStoreError> + std::fmt::Display,
    {
        match result {
            Ok(value) => {
                self.commit().await.map_err(unavailable).map_err(E::from)?;
                Ok(value)
            }
            Err(error) => match self.rollback().await {
                Ok(()) => Err(error),
                Err(rollback_error) => Err(E::from(CognitiveStoreError::Unavailable(format!(
                    "SQLite rollback was not acknowledged after operation error ({error}): {rollback_error}"
                )))),
            },
        }
    }

    async fn settle(self, settlement: Settlement) -> Result<(), sqlx::Error> {
        let transaction = self.transaction;
        let mut pending = Box::pin(async move {
            match settlement {
                Settlement::Commit => transaction.commit().await,
                Settlement::Rollback => transaction.rollback().await,
            }
        });
        // Locals drop in reverse order, including while awaiting SQLite's ACK.
        let attempt = self.attempt;
        pending.as_mut().await?;
        attempt.acknowledge();
        Ok(())
    }
}
