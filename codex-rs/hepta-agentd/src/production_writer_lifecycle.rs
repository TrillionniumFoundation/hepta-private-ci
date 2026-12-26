//! Explicit close of the sole original durable host.
use super::*;

impl AgentdProductionWriterHost {
    /// Close the original pool before releasing this host's owner fences.
    /// Other host clones or retained mutation users cause refusal. Callers
    /// must await completion; cancelling this future is not a close barrier.
    pub async fn close(self) -> Result<(), AgentdError> {
        let Self {
            spawn_generation: _,
            writer,
            dispatchers,
            grants,
            previous_notes,
            previous_calculator,
            cognitive_runtime,
            mutation,
            recovered_source_anchor: _,
            reconcile_cursor,
            #[cfg(target_os = "linux")]
            terminal_owner_claimed,
        } = self;
        #[cfg(target_os = "linux")]
        drop(terminal_owner_claimed);
        drop((
            dispatchers,
            grants,
            previous_notes,
            previous_calculator,
            cognitive_runtime,
            mutation,
            reconcile_cursor,
        ));
        let writer = Arc::try_unwrap(writer).map_err(|_| {
            AgentdError::Invalid("cannot close a shared original writer host".into())
        })?;
        writer
            .close()
            .await
            .map_err(|error| AgentdError::Protocol(error.to_string()))
    }
}
