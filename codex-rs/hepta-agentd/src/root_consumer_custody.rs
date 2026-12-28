//! Keep the original registered File through queued work and unconsumed results.
//! Cancellation stops only a still-queued blocking job. An entered filesystem
//! operation retains custody until it actually returns and its owners retire.

use std::fs::File;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_contracts::FinalUseAuthority;

use super::protocol;
use super::remaining;
use crate::AgentdError;
use crate::AgentdRootAuthoritySession;

// Field order retires the work's captured streams/owners before its File.
struct ConsumerOpenJob<F> {
    open: F,
    end: Instant,
    writer_file: Arc<File>,
}

// A detached worker can finish after its waiter was cancelled. Its returned
// owner is retired before the final File, even if nobody polls the JoinHandle.
pub(super) struct ConsumerOpenResult {
    value: Result<FinalUseAuthority, AgentdError>,
    writer_file: Arc<File>,
}

impl<F> ConsumerOpenJob<F>
where
    F: FnOnce(Instant) -> Result<FinalUseAuthority, AgentdError>,
{
    fn run(self) -> ConsumerOpenResult {
        let Self {
            open,
            end,
            writer_file,
        } = self;
        let value = (|| {
            remaining(end)?;
            let owner = open(end)?;
            remaining(end)?;
            Ok(owner)
        })();
        ConsumerOpenResult { value, writer_file }
    }
}

impl ConsumerOpenResult {
    pub(super) fn into_owner(
        self,
        session: &AgentdRootAuthoritySession,
    ) -> Result<FinalUseAuthority, AgentdError> {
        let retained = session.registered_writer_file().map_err(protocol)?;
        if !Arc::ptr_eq(&retained, &self.writer_file) {
            return Err(protocol(
                "consumer work differs from the registered writer File",
            ));
        }
        self.value
    }
}

struct ConsumerOpenWait {
    worker: tokio::task::JoinHandle<ConsumerOpenResult>,
}
impl Drop for ConsumerOpenWait {
    fn drop(&mut self) {
        // Tokio can discard a queued blocking closure. It cannot terminate one
        // already running; that job/result keeps its own original File share.
        self.worker.abort();
    }
}

pub(super) async fn open_before<F>(
    writer_file: Arc<File>,
    end: Instant,
    open: F,
) -> Result<ConsumerOpenResult, AgentdError>
where
    F: FnOnce(Instant) -> Result<FinalUseAuthority, AgentdError> + Send + 'static,
{
    remaining(end)?;
    let job = ConsumerOpenJob {
        open,
        end,
        writer_file,
    };
    let mut wait = ConsumerOpenWait {
        worker: tokio::task::spawn_blocking(move || job.run()),
    };
    let result = tokio::time::timeout_at(tokio::time::Instant::from_std(end), &mut wait.worker)
        .await
        .map_err(|_| protocol("original Root consumer deadline elapsed"))?
        .map_err(protocol)?;
    remaining(end)?;
    Ok(result)
}

#[cfg(test)]
#[path = "root_consumer_custody_tests.rs"]
mod tests;
