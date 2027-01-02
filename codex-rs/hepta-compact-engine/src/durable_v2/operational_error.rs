//! Actionable failures at the durable compaction boundary.

use super::CompactionAdmissionErrorV1;
use super::CompactionCoordinatorErrorV2;
use super::DurableCompactionError;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum CompactionErrorClassV1 {
    InvalidInput,
    TrustRejected,
    Conflict,
    CapacityExceeded,
    CommitOutcomeUnknown,
    StorageCorrupt,
    RecoveryRequired,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum CompactionRecoveryDirectiveV1 {
    DoNotRetry,
    AwaitManifestOrOperator,
    QueryOriginalOperation,
    ApplyBackpressureOrGenerationHandoff,
    StopWritesAndQuarantine,
    RunReconciler,
}

/// Keep the durable failure and its recovery advice available to product callers.
/// Advice does not perform a retry or grant permission to mutate the store.
pub trait CompactionErrorSemanticsV1 {
    fn error_class(&self) -> CompactionErrorClassV1;

    fn recovery_directive(&self) -> CompactionRecoveryDirectiveV1 {
        match self.error_class() {
            CompactionErrorClassV1::InvalidInput => CompactionRecoveryDirectiveV1::DoNotRetry,
            CompactionErrorClassV1::TrustRejected => {
                CompactionRecoveryDirectiveV1::AwaitManifestOrOperator
            }
            CompactionErrorClassV1::Conflict | CompactionErrorClassV1::CommitOutcomeUnknown => {
                // A conflict can also mean that the idempotency key was reused
                // with different input. Do not blindly reacquire and replay.
                CompactionRecoveryDirectiveV1::QueryOriginalOperation
            }
            CompactionErrorClassV1::CapacityExceeded => {
                CompactionRecoveryDirectiveV1::ApplyBackpressureOrGenerationHandoff
            }
            CompactionErrorClassV1::RecoveryRequired => {
                // Advice only: unavailable external trust still has to be
                // restored; no local retry or authority is manufactured here.
                CompactionRecoveryDirectiveV1::RunReconciler
            }
            CompactionErrorClassV1::StorageCorrupt => {
                CompactionRecoveryDirectiveV1::StopWritesAndQuarantine
            }
        }
    }
}

impl CompactionErrorSemanticsV1 for DurableCompactionError {
    fn error_class(&self) -> CompactionErrorClassV1 {
        match self {
            Self::Invalid(_) => CompactionErrorClassV1::InvalidInput,
            Self::Conflict(_) => CompactionErrorClassV1::Conflict,
            Self::Corrupt(_) => CompactionErrorClassV1::StorageCorrupt,
            Self::Capacity(_) => CompactionErrorClassV1::CapacityExceeded,
            Self::ClockUnavailable => CompactionErrorClassV1::RecoveryRequired,
            Self::ClockRollback => CompactionErrorClassV1::TrustRejected,
            Self::Sql(_) => CompactionErrorClassV1::CommitOutcomeUnknown,
        }
    }
}

impl CompactionErrorSemanticsV1 for CompactionCoordinatorErrorV2 {
    fn error_class(&self) -> CompactionErrorClassV1 {
        match self {
            Self::Durable(error) => error.error_class(),
            Self::Admission(CompactionAdmissionErrorV1::Trust(_)) => {
                CompactionErrorClassV1::TrustRejected
            }
            Self::Admission(_) | Self::Invalid(_) => CompactionErrorClassV1::InvalidInput,
            Self::Corrupt(_) => CompactionErrorClassV1::StorageCorrupt,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn durable_conflict_and_sql_failure_require_reading_the_original_operation() {
        for error in [
            DurableCompactionError::Conflict("operation identity changed".to_string()),
            DurableCompactionError::Sql(sqlx::Error::PoolClosed),
        ] {
            assert_eq!(
                CompactionCoordinatorErrorV2::from(error).recovery_directive(),
                CompactionRecoveryDirectiveV1::QueryOriginalOperation
            );
        }
    }
}
