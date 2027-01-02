//! One cancellation owner for acquisition, mutation and SQLite settlement.

use std::sync::Arc;

use super::CognitiveCommitGate;
use super::CognitiveStore;
use super::CognitiveStoreError;
use super::CognitiveStoreOpenGuard;
use super::gate::TransactionAttempt;
use super::unavailable;
use sqlx::Sqlite;
use sqlx::SqliteConnection;
use sqlx::Transaction;

pub(crate) struct CognitiveWriteTransaction {
    // Fields drop in declaration order: fence before SQLx queues rollback.
    attempt: TransactionAttempt,
    transaction: Transaction<'static, Sqlite>,
    gate: CognitiveCommitGate,
    open_guard: Option<Arc<CognitiveStoreOpenGuard>>,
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
        // Protected Dirty refresh is valid only while holding the actual writer
        // lock. Unmanaged federation keeps its original deferred-read behavior.
        let begin = match begin {
            WriteBegin::Deferred
                if self.bound_publication.is_some() || self.commit_gate.is_managed() =>
            {
                WriteBegin::Immediate
            }
            begin => begin,
        };
        let task = self.commit_gate.track_acquisition().map_err(unavailable)?;
        let pool = self.pool.clone();
        let open_guard = self._open_guard.clone();
        let (reply, acquisition) = tokio::sync::oneshot::channel();
        let mut acquisition = Box::pin(acquisition);
        drop(tokio::spawn(async move {
            let _task = task;
            let _open_guard = open_guard;
            let result = match begin {
                WriteBegin::Immediate => pool.begin_with("BEGIN IMMEDIATE").await,
                WriteBegin::Deferred => pool.begin().await,
            };
            if let Err(Ok(transaction)) = reply.send(result) {
                // A cancelled caller stops waiting; this owner keeps the
                // acquired transaction until rollback has completed.
                let _ = transaction.rollback().await;
            }
        }));
        let attempt = self.commit_gate.transition_attempt();
        let transaction = match acquisition.as_mut().await.map_err(unavailable)? {
            Ok(transaction) => transaction,
            Err(error) => {
                // SQLite has confirmed that BEGIN did not acquire a write
                // transaction when it returns SQLITE_BUSY (5). This exception
                // does not apply to mutation/settlement or a missing reply.
                let rejected_begin = matches!(
                    &error,
                    sqlx::Error::Database(database)
                        if database.try_downcast_ref::<sqlx::sqlite::SqliteError>().is_some()
                            && database.code().as_deref() == Some("5")
                );
                if matches!(&error, sqlx::Error::PoolClosed) || rejected_begin {
                    attempt.acknowledge();
                }
                return Err(unavailable(error));
            }
        };
        let transaction = CognitiveWriteTransaction {
            attempt,
            transaction,
            gate: self.commit_gate.clone(),
            open_guard: self._open_guard.clone(),
        };
        // BEGIN may have waited behind a publication that closed the earlier
        // Dirty permission. Refresh it only after acquiring this writer lock.
        let permission: Result<(), CognitiveStoreError> = async {
            if let Some(publication) = &self.bound_publication {
                publication.begin_writes().await.map_err(unavailable)?;
            } else if self.commit_gate.is_managed() {
                drop(self.commit_gate.checkpoint_attempt());
                return Err(CognitiveStoreError::Unavailable(
                    "managed writer has no bound checkpoint coordinator".to_string(),
                ));
            }
            self.commit_gate.require_open()
        }
        .await;
        if let Err(error) = permission {
            // Return failure only after the same owned transaction has settled.
            return transaction.finish(Err(error)).await;
        }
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
        let task = self.gate.track_task();
        let open_guard = self.open_guard;
        let (reply, pending) = tokio::sync::oneshot::channel();
        let mut pending = Box::pin(pending);
        drop(tokio::spawn(async move {
            let _task = task;
            let _open_guard = open_guard;
            let result = match settlement {
                Settlement::Commit => transaction.commit().await,
                Settlement::Rollback => transaction.rollback().await,
            };
            let _ = reply.send(result);
        }));
        // Fence before dropping the receiver. The owner task keeps waiting for
        // SQLite even if its caller no longer wants the result.
        let attempt = self.attempt;
        pending.as_mut().await.map_err(|error| {
            sqlx::Error::Protocol(format!("owned SQLite settlement task ended: {error}"))
        })??;
        attempt.acknowledge();
        Ok(())
    }
}

#[cfg(test)]
#[path = "cognitive_write_acquisition_tests.rs"]
mod tests;
