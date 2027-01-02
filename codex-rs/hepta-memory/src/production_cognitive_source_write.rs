//! The source row and its terminal proof share one actual SQLite transaction.
//! Every exit acknowledges real commit/rollback; cancellation fences the pool.

use super::*;
use crate::cognitive_store::CognitiveWriteTransaction;
use crate::cognitive_store::TransactionAttempt;
use sqlx::Sqlite;
use sqlx::Transaction;

pub(crate) struct CognitiveSourceWriteTransaction {
    // Drop this first if the caller cancels at any await after acquisition.
    attempt: TransactionAttempt,
    pub(crate) transaction: CognitiveWriteTransaction,
}

impl CognitiveSourceWriteTransaction {
    pub(crate) async fn begin(store: &CognitiveStore) -> Result<Self, String> {
        let attempt = store.commit_gate.transition_attempt();
        let mut acquisition = Box::pin(store.begin_write_transaction());
        let acquisition_attempt = attempt;
        let transaction = acquisition
            .as_mut()
            .await
            .map_err(|error| error.to_string())?;
        drop(acquisition);
        Ok(Self {
            attempt: acquisition_attempt,
            transaction,
        })
    }

    pub(crate) async fn finish(
        self,
        result: CognitiveSourceTransactionOutcome,
    ) -> Result<ProductionTargetOutcome, String> {
        if let Err(error) = self.settle(result.commit).await {
            let reason = if result.commit {
                error
            } else {
                match &result.outcome {
                    ProductionTargetOutcome::NotApplied { reason }
                    | ProductionTargetOutcome::Rejected { reason }
                    | ProductionTargetOutcome::Indeterminate { reason } => format!(
                        "SQLite rollback was not acknowledged after operation error ({reason}): {error}"
                    ),
                    ProductionTargetOutcome::Committed { .. }
                    | ProductionTargetOutcome::Hos2ProtocolConflict { .. } => error,
                }
            };
            return Err(reason);
        }
        Ok(result.outcome)
    }

    pub(crate) async fn settle(self, commit: bool) -> Result<(), String> {
        let transaction = self.transaction;
        let mut pending = Box::pin(async move {
            if commit {
                transaction.commit().await
            } else {
                transaction.rollback().await
            }
        });
        let settlement = self.attempt;
        pending.as_mut().await.map_err(|error| error.to_string())?;
        settlement.acknowledge();
        Ok(())
    }
}

pub(crate) struct CognitiveSourceTransactionOutcome {
    pub(crate) outcome: ProductionTargetOutcome,
    pub(crate) commit: bool,
}

impl CognitiveSourceOutboxTarget {
    pub(crate) async fn apply_transaction(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        request: &ProductionDispatchRequest,
    ) -> CognitiveSourceTransactionOutcome {
        let mut commit = false;
        let outcome = async {
            let (draft, expected_predecessor) = match self.decode_request(request) {
                Ok(value) => value,
                Err(reason) => return ProductionTargetOutcome::Rejected { reason },
            };
            if let Err(error) = self.store.authorize(&self.access, &draft.scope) {
                return ProductionTargetOutcome::Rejected {
                    reason: error.to_string(),
                };
            }
            match Self::terminal_proof(&mut **transaction, request).await {
                Ok(Some(observation)) => {
                    let outcome = match observation {
                        CognitiveSourceTerminalObservation::Applied { receipt } => {
                            ProductionTargetOutcome::Committed { receipt }
                        }
                        CognitiveSourceTerminalObservation::NotApplied => {
                            ProductionTargetOutcome::NotApplied {
                                reason: PREDECESSOR_MISMATCH.to_string(),
                            }
                        }
                        CognitiveSourceTerminalObservation::Quarantined { reason } => {
                            ProductionTargetOutcome::Rejected { reason }
                        }
                        CognitiveSourceTerminalObservation::Indeterminate { reason }
                        | CognitiveSourceTerminalObservation::Unavailable { reason } => {
                            ProductionTargetOutcome::Indeterminate { reason }
                        }
                    };
                    commit = true;
                    return outcome;
                }
                Ok(None) => {}
                Err(error) => {
                    return ProductionTargetOutcome::Indeterminate {
                        reason: error.to_string(),
                    };
                }
            }

            let source_id = SourceEventId::for_event(
                self.store.owner_agent_id(),
                &draft.scope,
                draft.kind,
                &draft.event_key,
            );
            let content_sha256 = Sha256Digest::for_bytes(&draft.content);
            let (scope_kind, workspace_sha256) = draft.scope.database_parts();
            let exact: Result<i64, sqlx::Error> = sqlx::query_scalar(
                "SELECT COUNT(*) FROM source_ledger
                 WHERE source_id = ? AND source_revision = 1 AND owner_agent_id = ?
                   AND scope_kind = ? AND workspace_sha256 IS ? AND source_kind = ?
                   AND content = ? AND content_sha256 = ? AND observed_at_unix_seconds = ?",
            )
            .bind(source_id.as_str())
            .bind(self.store.owner_agent_id().as_str())
            .bind(scope_kind)
            .bind(workspace_sha256)
            .bind(draft.kind.as_str())
            .bind(&draft.content)
            .bind(content_sha256.as_str())
            .bind(draft.observed_at_unix_seconds)
            .fetch_one(&mut **transaction)
            .await;
            match exact {
                Ok(1) => {
                    let receipt = Self::receipt(&SourceRevisionId::new(source_id));
                    if let Err(reason) =
                        Self::insert_terminal_proof_tx(transaction, request, "applied", &receipt)
                            .await
                    {
                        return ProductionTargetOutcome::Indeterminate { reason };
                    }
                    commit = true;
                    return ProductionTargetOutcome::Committed { receipt };
                }
                Ok(_) => {}
                Err(error) => {
                    return ProductionTargetOutcome::Indeterminate {
                        reason: error.to_string(),
                    };
                }
            }

            let same_identity: Result<i64, sqlx::Error> = sqlx::query_scalar(
                "SELECT COUNT(*) FROM source_ledger WHERE source_id = ? AND source_revision = 1",
            )
            .bind(source_id.as_str())
            .fetch_one(&mut **transaction)
            .await;
            match same_identity {
                Ok(0) => {}
                Ok(_) => {
                    return ProductionTargetOutcome::Rejected {
                        reason: "destination source identity exists with different semantics"
                            .to_string(),
                    };
                }
                Err(error) => {
                    return ProductionTargetOutcome::Indeterminate {
                        reason: error.to_string(),
                    };
                }
            }

            // source_ledger is create-only: the authoritative predecessor for
            // an absent source identity is None. Compare the operation CAS
            // expectation while holding the same BEGIN IMMEDIATE transaction
            // that will publish the destination row.
            if expected_predecessor.is_some() {
                let reason = PREDECESSOR_MISMATCH.to_string();
                if let Err(error) =
                    Self::insert_terminal_proof_tx(transaction, request, "not_applied", &reason)
                        .await
                {
                    return ProductionTargetOutcome::Indeterminate { reason: error };
                }
                commit = true;
                return ProductionTargetOutcome::NotApplied { reason };
            }

            let id = match self
                .store
                .append_source_tx(transaction, &self.access, &draft)
                .await
            {
                Ok(id) => id,
                Err(error) => return Self::append_error_outcome(error),
            };
            let receipt = Self::receipt(&id);
            if let Err(reason) =
                Self::insert_terminal_proof_tx(transaction, request, "applied", &receipt).await
            {
                return ProductionTargetOutcome::Indeterminate { reason };
            }
            commit = true;
            ProductionTargetOutcome::Committed { receipt }
        }
        .await;
        CognitiveSourceTransactionOutcome { outcome, commit }
    }
}
