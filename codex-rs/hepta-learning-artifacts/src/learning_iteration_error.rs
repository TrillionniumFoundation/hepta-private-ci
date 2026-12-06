//! Errors from bounded learning-iteration validation.

use std::error::Error;
use std::fmt;

use crate::CellBundleError;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum LearningIterationError {
    InvalidEnvelope(String),
    InvalidBudget,
    EmptyEvidence,
    OwnerConflict,
    WrongOwner,
    WrongOperation,
    WrongStage,
    StalePredecessor,
    DeadlineExceeded,
    InvalidTimestamp,
    ContextMismatch,
    UpdateScopeMismatch,
    SlowReleaseRequired,
    CapacityExceeded,
    Bundle(CellBundleError),
    SnapshotMismatch,
}
impl fmt::Display for LearningIterationError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for LearningIterationError {}
impl From<CellBundleError> for LearningIterationError {
    fn from(error: CellBundleError) -> Self {
        Self::Bundle(error)
    }
}

