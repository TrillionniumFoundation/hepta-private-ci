//! Observational completion of bounded learning work on the original owner pool.
//!
//! Waiting may expire while a durable owner still runs. The original worker
//! keeps its permit, watchdog and captured owners until it actually finishes.
//! A late result remains inspectable without repeating a write or authorizing
//! physical execution. Dropping this observation never aborts owner work.

use std::error::Error as StdError;
use std::fmt;

use super::AgentdIntelligenceProductError;

/// An unresolved local result, never permission to repeat its operation.
/// The only sender belongs to the supervisor of the original owner operation.
pub struct AgentdIntelligenceIoObservationV1<T> {
    receiver: tokio::sync::oneshot::Receiver<Result<T, AgentdIntelligenceProductError>>,
}

impl<T> fmt::Debug for AgentdIntelligenceIoObservationV1<T> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("AgentdIntelligenceIoObservationV1 { retained_result }")
    }
}

impl<T> AgentdIntelligenceIoObservationV1<T> {
    pub(crate) fn channel() -> (
        Self,
        tokio::sync::oneshot::Sender<Result<T, AgentdIntelligenceProductError>>,
    ) {
        let (sender, receiver) = tokio::sync::oneshot::channel();
        (Self { receiver }, sender)
    }

    pub(crate) async fn wait_result(&mut self) -> Result<T, AgentdIntelligenceProductError> {
        (&mut self.receiver)
            .await
            .map_err(|_| AgentdIntelligenceProductError::WorkerCrashed)?
    }

    /// Wait for the one original operation's result. This performs no owner
    /// admission, replay, signing, append or physical dispatch.
    pub async fn observe(mut self) -> Result<T, AgentdIntelligenceProductError> {
        self.wait_result().await
    }
}

/// Distinguish refusal before scheduling from an unresolved admitted operation.
/// Pending must not be interpreted as absence of a committed learning event.
pub enum AgentdIntelligenceIoErrorV1<T> {
    NotStarted(AgentdIntelligenceProductError),
    Pending(AgentdIntelligenceIoObservationV1<T>),
    WorkerFailed(AgentdIntelligenceProductError),
}

impl<T> AgentdIntelligenceIoErrorV1<T> {
    pub const fn code(&self) -> &'static str {
        match self {
            Self::NotStarted(_) => "agentd.intelligence.learning_io.not_started",
            Self::Pending(_) => "agentd.intelligence.learning_io.pending",
            Self::WorkerFailed(_) => "agentd.intelligence.learning_io.worker_failed",
        }
    }
}

impl<T> fmt::Debug for AgentdIntelligenceIoErrorV1<T> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::NotStarted(error) => formatter.debug_tuple("NotStarted").field(error).finish(),
            Self::Pending(observation) => {
                formatter.debug_tuple("Pending").field(observation).finish()
            }
            Self::WorkerFailed(error) => {
                formatter.debug_tuple("WorkerFailed").field(error).finish()
            }
        }
    }
}

impl<T> fmt::Display for AgentdIntelligenceIoErrorV1<T> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.code())
    }
}

impl<T> StdError for AgentdIntelligenceIoErrorV1<T> {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::NotStarted(error) | Self::WorkerFailed(error) => Some(error),
            Self::Pending(_) => None,
        }
    }
}
