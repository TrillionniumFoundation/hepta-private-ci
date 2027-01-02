//! Retain the original streaming cut through its exact SQLite completion.

use super::*;
use crate::cognitive_store::TransactionAttempt;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::task::JoinHandle;

enum CompletionCommand {
    Complete,
    #[cfg(test)]
    InstallProgress {
        callback: Box<dyn FnMut() -> bool + Send>,
        installed: oneshot::Sender<()>,
    },
}

/// Field order fences abandonment before the sole command sender is dropped.
/// All SQLite work stays in the real owning task and existing barrier pool.
pub(super) struct StreamingBoundEffectEntry {
    attempt: TransactionAttempt,
    commands: mpsc::UnboundedSender<CompletionCommand>,
    owner: JoinHandle<Result<(), ProductionWriterError>>,
}

impl StreamingBoundEffectEntry {
    pub(super) async fn open(
        writer: &ProductionDurableWriter,
        claim: &DurableDispatchClaim,
        request: &ProductionDispatchRequest,
        dispatch_event_id: &str,
    ) -> Result<Option<Self>, ProductionWriterError> {
        if !writer.store.commit_gate.is_managed() {
            return Ok(None);
        }
        let attempt = writer.store.commit_gate.transition_attempt();
        let (commands, receiver) = mpsc::unbounded_channel();
        let (prepared, preparation) = oneshot::channel();
        let writer = writer.clone();
        let claim = claim.clone();
        let request = request.clone();
        let dispatch_event_id = dispatch_event_id.to_owned();
        let owner = tokio::spawn(async move {
            own_original_cut(
                writer,
                claim,
                request,
                dispatch_event_id,
                receiver,
                prepared,
            )
            .await
        });
        let bound = Self {
            attempt,
            commands,
            owner,
        };
        if preparation.await.is_err() {
            let Self {
                attempt,
                commands,
                owner,
            } = bound;
            drop(attempt);
            drop(commands);
            return match owner.await {
                Ok(Err(error)) => Err(error),
                Ok(Ok(())) => Err(ProductionWriterError::Durability(
                    "original streaming cut ended without its preparation acknowledgement"
                        .to_owned(),
                )),
                Err(error) => Err(ProductionWriterError::Durability(format!(
                    "original streaming cut owner: {error}"
                ))),
            };
        }
        Ok(Some(bound))
    }

    pub(super) async fn release_after_stream_completion(self) -> Result<(), ProductionWriterError> {
        let Self {
            attempt,
            commands,
            owner,
        } = self;
        let requested = commands.send(CompletionCommand::Complete).is_ok();
        drop(commands);
        owner.await.map_err(|error| {
            ProductionWriterError::Durability(format!(
                "original streaming cut completion owner: {error}"
            ))
        })??;
        if !requested {
            return Err(ProductionWriterError::Durability(
                "original streaming cut did not accept completion".to_owned(),
            ));
        }
        // The real rollback and the exact connection's shutdown both returned.
        attempt.acknowledge();
        Ok(())
    }

    pub(super) async fn refuse_completion(self) -> Result<(), ProductionWriterError> {
        let Self {
            attempt,
            commands,
            owner,
        } = self;
        // PREPARED cannot acknowledge an entry. Fence before the original cut
        // drains, while the complete Ready still retains its owner lifetime.
        drop(attempt);
        drop(commands);
        match owner.await {
            Ok(Err(ProductionWriterError::StaleReceipt)) => Ok(()),
            Ok(Err(error)) => Err(error),
            Ok(Ok(())) => Err(ProductionWriterError::Durability(
                "original streaming cut completed without an entry request".to_owned(),
            )),
            Err(error) => Err(ProductionWriterError::Durability(format!(
                "original refused streaming cut owner: {error}"
            ))),
        }
    }

    #[cfg(test)]
    pub(super) async fn install_completion_progress_for_test<F>(
        &mut self,
        callback: F,
    ) -> Result<(), ProductionWriterError>
    where
        F: FnMut() -> bool + Send + 'static,
    {
        let (installed, acknowledgement) = oneshot::channel();
        self.commands
            .send(CompletionCommand::InstallProgress {
                callback: Box::new(callback),
                installed,
            })
            .map_err(|_| ProductionWriterError::StaleReceipt)?;
        acknowledgement
            .await
            .map_err(|_| ProductionWriterError::StaleReceipt)
    }
}

async fn own_original_cut(
    writer: ProductionDurableWriter,
    claim: DurableDispatchClaim,
    request: ProductionDispatchRequest,
    dispatch_event_id: String,
    mut commands: mpsc::UnboundedReceiver<CompletionCommand>,
    prepared: oneshot::Sender<()>,
) -> Result<(), ProductionWriterError> {
    let checked = writer.clone();
    let completion = writer
        .store
        .with_owned_checkpoint_barrier(move |transaction| {
            Box::pin(async move {
                operation_claims::require_entered_transaction(transaction, &checked.store, &claim)
                    .await?;
                checked
                    .lease
                    .require_dispatch_entry_transaction(
                        transaction,
                        &request.occurrence_key,
                        &dispatch_event_id,
                        &request.operation_digest,
                    )
                    .await?;
                checked.effect_entry_live_check(&claim)?;
                checked
                    .acknowledge_bound_owner_transaction(transaction)
                    .await?;
                checked.effect_entry_live_check(&claim)?;
                prepared
                    .send(())
                    .map_err(|_| ProductionWriterError::StaleReceipt)?;
                #[cfg(not(test))]
                let result = match commands.recv().await {
                    Some(CompletionCommand::Complete) => Ok(()),
                    None => Err(ProductionWriterError::StaleReceipt),
                };
                #[cfg(test)]
                let result = loop {
                    let Some(command) = commands.recv().await else {
                        break Err(ProductionWriterError::StaleReceipt);
                    };
                    match command {
                        CompletionCommand::Complete => break Ok(()),
                        CompletionCommand::InstallProgress {
                            callback,
                            installed,
                        } => {
                            {
                                let mut handle =
                                    transaction.lock_handle().await.map_err(|error| {
                                        ProductionWriterError::Durability(error.to_string())
                                    })?;
                                handle.set_progress_handler(/*num_ops*/ 1, callback);
                            }
                            installed
                                .send(())
                                .map_err(|_| ProductionWriterError::StaleReceipt)?;
                        }
                    }
                };
                result
            })
        })
        .await
        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
    let operation = completion
        .operation
        .map_err(|error| ProductionWriterError::Durability(error.to_string()))
        .and_then(|result| result);
    match (operation, completion.rollback, completion.close) {
        (result, Ok(()), Ok(())) => result,
        (operation, rollback, close) => {
            drop(writer.store.commit_gate.transition_attempt());
            let original = operation
                .err()
                .map(|error| error.to_string())
                .unwrap_or_else(|| "completed body".to_owned());
            let rollback = rollback
                .err()
                .map(|error| error.to_string())
                .unwrap_or_else(|| "acknowledged".to_owned());
            let close = close
                .err()
                .map(|error| error.to_string())
                .unwrap_or_else(|| "acknowledged".to_owned());
            Err(ProductionWriterError::Durability(format!(
                "{original}; original streaming cut rollback: {rollback}; exact connection close: {close}",
            )))
        }
    }
}
