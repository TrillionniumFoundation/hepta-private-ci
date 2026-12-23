//! Shared original learning-owner errors.

use std::error::Error;
use std::fmt;

use codex_hepta_learning_artifacts::LearningIterationError;
use codex_hepta_learning_ledger::SignedEvidenceError;

use crate::PlasticityRuntimeCallErrorV1;

#[derive(Debug)]
pub enum LearningIterationRuntimeErrorV1 {
    Validation(LearningIterationError),
    WrongScope,
    Unavailable,
    QueueFull,
    DeadlineExceeded,
    OwnerUnavailable(&'static str),
    CommitUncertain,
    #[cfg(unix)]
    Checkpoint(crate::LearningIterationCheckpointErrorV1),
    Evidence(SignedEvidenceError),
    Proposal(PlasticityRuntimeCallErrorV1),
}
impl fmt::Display for LearningIterationRuntimeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for LearningIterationRuntimeErrorV1 {}
impl From<LearningIterationError> for LearningIterationRuntimeErrorV1 {
    fn from(error: LearningIterationError) -> Self {
        Self::Validation(error)
    }
}
