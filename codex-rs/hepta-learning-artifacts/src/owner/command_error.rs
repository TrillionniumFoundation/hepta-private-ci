use super::ArtifactOwnerCapabilityError;
use super::ArtifactOwnerCommandDecodeError;
use super::ArtifactOwnerReconciliationError;
use super::ArtifactOwnerStatusError;
use super::OwnerJournalError;
use crate::LearningArtifactOwnerServiceError;
use std::error::Error as StdError;
use std::fmt;

#[derive(Debug)]
pub enum ArtifactOwnerCommandError {
    Config(super::ArtifactOwnerConfigError),
    Capability(ArtifactOwnerCapabilityError),
    Journal(OwnerJournalError),
    Decode(ArtifactOwnerCommandDecodeError),
    Service(LearningArtifactOwnerServiceError),
    Admission(crate::ArtifactAdmissionError),
    Storage(crate::ArtifactStorageError),
    Reconciliation(ArtifactOwnerReconciliationError),
    Status(ArtifactOwnerStatusError),
    Io(std::io::Error),
    Owner(String),
    Poisoned,
    InvalidState,
    NotReady,
    RecoveryNotRequired,
    RecoveryOperationMismatch,
    RequestTimeMismatch,
    UnexpectedPayload,
    SnapshotPath,
    KeyringRollback,
}

impl ArtifactOwnerCommandError {
    #[must_use]
    pub const fn code(&self) -> &'static str {
        match self {
            Self::Config(_) => "config",
            Self::Capability(_) => "unauthorized",
            Self::Journal(OwnerJournalError::ReplayConflict) => "replay_conflict",
            Self::Journal(_) => "request_journal",
            Self::Decode(_) => "invalid_command",
            Self::Service(_) => "owner_service",
            Self::Admission(_) => "admission",
            Self::Storage(_) => "storage",
            Self::Reconciliation(_) => "reconciliation",
            Self::Status(_) => "status",
            Self::Io(_) => "io",
            Self::Owner(_) => "owner",
            Self::Poisoned => "poisoned",
            Self::InvalidState => "invalid_state",
            Self::NotReady => "not_ready",
            Self::RecoveryNotRequired => "recovery_not_required",
            Self::RecoveryOperationMismatch => "recovery_operation_mismatch",
            Self::RequestTimeMismatch => "request_time_mismatch",
            Self::UnexpectedPayload => "unexpected_payload",
            Self::SnapshotPath => "snapshot_path",
            Self::KeyringRollback => "keyring_rollback",
        }
    }
}

impl fmt::Display for ArtifactOwnerCommandError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for ArtifactOwnerCommandError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Config(error) => Some(error),
            Self::Capability(error) => Some(error),
            Self::Journal(error) => Some(error),
            Self::Decode(error) => Some(error),
            Self::Service(error) => Some(error),
            Self::Admission(error) => Some(error),
            Self::Storage(error) => Some(error),
            Self::Reconciliation(error) => Some(error),
            Self::Status(error) => Some(error),
            Self::Io(error) => Some(error),
            Self::Owner(_)
            | Self::Poisoned
            | Self::InvalidState
            | Self::NotReady
            | Self::RecoveryNotRequired
            | Self::RecoveryOperationMismatch
            | Self::RequestTimeMismatch
            | Self::UnexpectedPayload
            | Self::SnapshotPath
            | Self::KeyringRollback => None,
        }
    }
}

impl From<super::ArtifactOwnerConfigError> for ArtifactOwnerCommandError {
    fn from(value: super::ArtifactOwnerConfigError) -> Self {
        Self::Config(value)
    }
}

impl From<ArtifactOwnerCapabilityError> for ArtifactOwnerCommandError {
    fn from(value: ArtifactOwnerCapabilityError) -> Self {
        Self::Capability(value)
    }
}

impl From<OwnerJournalError> for ArtifactOwnerCommandError {
    fn from(value: OwnerJournalError) -> Self {
        Self::Journal(value)
    }
}

impl From<ArtifactOwnerCommandDecodeError> for ArtifactOwnerCommandError {
    fn from(value: ArtifactOwnerCommandDecodeError) -> Self {
        Self::Decode(value)
    }
}

impl From<LearningArtifactOwnerServiceError> for ArtifactOwnerCommandError {
    fn from(value: LearningArtifactOwnerServiceError) -> Self {
        Self::Service(value)
    }
}

impl From<crate::ArtifactAdmissionError> for ArtifactOwnerCommandError {
    fn from(value: crate::ArtifactAdmissionError) -> Self {
        Self::Admission(value)
    }
}

impl From<crate::ArtifactStorageError> for ArtifactOwnerCommandError {
    fn from(value: crate::ArtifactStorageError) -> Self {
        Self::Storage(value)
    }
}

impl From<ArtifactOwnerReconciliationError> for ArtifactOwnerCommandError {
    fn from(value: ArtifactOwnerReconciliationError) -> Self {
        Self::Reconciliation(value)
    }
}

impl From<ArtifactOwnerStatusError> for ArtifactOwnerCommandError {
    fn from(value: ArtifactOwnerStatusError) -> Self {
        Self::Status(value)
    }
}

impl From<std::io::Error> for ArtifactOwnerCommandError {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value)
    }
}
