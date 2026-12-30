use std::error::Error as StdError;
use std::fmt;

use crate::HostDurabilityError;
use crate::OwnerJournalError;

#[derive(Debug)]
pub enum ArtifactOwnerReconciliationError {
    Io(std::io::Error),
    Journal(OwnerJournalError),
    SnapshotChanged,
    Durability(HostDurabilityError),
    PathBoundary,
    Capacity,
    CorruptBackup,
    RestoreTargetNotEmpty,
    UnsupportedSchema,
}

impl fmt::Display for ArtifactOwnerReconciliationError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for ArtifactOwnerReconciliationError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Io(error) => Some(error),
            Self::Durability(error) => Some(error),
            Self::Journal(error) => Some(error),
            Self::SnapshotChanged
            | Self::PathBoundary
            | Self::Capacity
            | Self::CorruptBackup
            | Self::RestoreTargetNotEmpty
            | Self::UnsupportedSchema => None,
        }
    }
}

impl From<std::io::Error> for ArtifactOwnerReconciliationError {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value)
    }
}

impl From<HostDurabilityError> for ArtifactOwnerReconciliationError {
    fn from(value: HostDurabilityError) -> Self {
        Self::Durability(value)
    }
}

impl From<OwnerJournalError> for ArtifactOwnerReconciliationError {
    fn from(value: OwnerJournalError) -> Self {
        Self::Journal(value)
    }
}
