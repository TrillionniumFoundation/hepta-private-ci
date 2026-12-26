//! The existing capacity-first writer path with read-only command observations.

use std::future::Future;
use std::sync::Arc;

use tokio::sync::oneshot;

use super::AuthBusAuthorityOwner;
use super::AuthBusReadPort;
use super::AuthorityCommand;
use super::observation::AuthBusMutationObservation;
use super::observation::CommandObservation;
use super::observation::observe_command;
use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityHost;
use crate::AuthBusOwnerDiagnostics;

impl AuthBusAuthorityOwner {
    /// Issue a read-only, single-use observation of this owner's actual writer.
    /// It does not reserve queue capacity or keep the owner or its leases alive.
    #[must_use]
    pub fn mutation_observation(&self) -> AuthBusMutationObservation {
        AuthBusMutationObservation::new(&self.state)
    }

    pub(super) async fn mutate<T, Factory, Operation, OperationFuture>(
        &self,
        make_operation: Factory,
    ) -> Result<T, AuthBusAuthorityError>
    where
        T: Send + 'static,
        Factory: FnOnce() -> Operation,
        Operation: FnOnce(Arc<AuthBusAuthorityHost>) -> OperationFuture + Send + 'static,
        OperationFuture: Future<Output = Result<T, AuthBusAuthorityError>> + Send + 'static,
    {
        let mut observation = CommandObservation::begin(&self.state);
        let mut waiter = observation.waiter();
        // Reserve capacity before copying borrowed input into an owned request.
        // Cancellation while waiting for capacity has not accepted any work.
        let permit = match self.writer.reserve().await {
            Ok(permit) => permit,
            Err(_) => {
                let result = Err(AuthBusAuthorityError::Storage(
                    "authority writer is unavailable".to_owned(),
                ));
                observation.finish(&result);
                waiter.acknowledged();
                return result;
            }
        };
        let operation = make_operation();
        let state = Arc::clone(&self.state);
        let (reply, response) = oneshot::channel();
        let accepted = observation.context();
        let command: AuthorityCommand = Box::new(move || {
            Box::pin(async move {
                observation.running();
                let context = observation.context();
                let result = observe_command(context, async {
                    state.lease.assert_current()?;
                    // A previous command can publish the external successor
                    // before its local checkpoint acknowledgement fails. Keep
                    // that frontier recognizable before another SQLite write.
                    state.host.sync_checkpoint().await?;
                    state.lease.assert_current()?;
                    observation.entered();
                    let result = operation(Arc::clone(&state.host)).await;
                    state.lease.assert_current()?;
                    result
                })
                .await;
                observation.finish(&result);
                // Release this request's lease references before waking its
                // caller. The response itself never owns authority state.
                drop(state);
                let _ = reply.send(result);
            })
        });
        // This synchronous insertion is the acceptance point. The worker never
        // cancels an accepted command when its response receiver is dropped.
        permit.send(command);
        accepted.accepted();
        let result = response.await.map_err(|_| {
            AuthBusAuthorityError::Storage(
                "authority writer stopped before acknowledging accepted work".to_owned(),
            )
        });
        waiter.acknowledged();
        result?
    }

    /// Close this sender and await the same writer draining accepted commands.
    /// The final checkpoint and pool close retain the real owner and both
    /// leases. Ordinary Drop still only drops the sender and detaches its task;
    /// it neither waits nor adopts stale lock files.
    pub async fn close(self) -> Result<(), AuthBusAuthorityError> {
        let Self {
            state,
            writer,
            writer_task,
            #[cfg(test)]
                host: _,
        } = self;
        drop(writer);
        let drained = writer_task.await.map_err(|error| {
            AuthBusAuthorityError::Storage(format!(
                "authority writer failed while closing: {error}"
            ))
        });
        let checkpoint = match drained {
            Ok(()) => state.host.sync_checkpoint().await,
            Err(error) => Err(error),
        };
        state.host.close().await;
        checkpoint
    }
}

impl AuthBusReadPort<'_> {
    /// A process-local snapshot, not durable state or mutation authority.
    /// Reading it performs no checkpoint reconciliation or storage mutation.
    #[must_use]
    pub fn owner_diagnostics(&self) -> AuthBusOwnerDiagnostics {
        self.owner.state.diagnostics.snapshot()
    }
}
