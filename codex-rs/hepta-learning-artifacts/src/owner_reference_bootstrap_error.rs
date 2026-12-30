use std::error::Error as StdError;
use std::fmt;

#[derive(Debug)]
pub enum ArtifactOwnerConfigError {
    Io(std::io::Error),
    Missing(&'static str),
    InvalidValue(&'static str),
    InvalidEntry(String),
    InvalidPath,
    InsecurePermissions,
    WrongSchema,
    NonCanonical,
    InvalidIdentifier,
    InvalidDigest,
    InvalidNumber,
    InvalidHex,
    Capacity,
    NonLoopbackTransport,
    WithdrawalScopeMismatch,
    Withdrawal(String),
    Keyring(String),
    RestartAnchorRequired,
    MigrationRequired,
    UnsupportedSchema,
    Durability(String),
}

impl fmt::Display for ArtifactOwnerConfigError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for ArtifactOwnerConfigError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Io(error) => Some(error),
            Self::Missing(_)
            | Self::InvalidValue(_)
            | Self::InvalidEntry(_)
            | Self::InvalidPath
            | Self::InsecurePermissions
            | Self::WrongSchema
            | Self::NonCanonical
            | Self::InvalidIdentifier
            | Self::InvalidDigest
            | Self::InvalidNumber
            | Self::InvalidHex
            | Self::Capacity
            | Self::NonLoopbackTransport
            | Self::WithdrawalScopeMismatch
            | Self::Withdrawal(_)
            | Self::Keyring(_)
            | Self::RestartAnchorRequired
            | Self::MigrationRequired
            | Self::UnsupportedSchema
            | Self::Durability(_) => None,
        }
    }
}

impl From<std::io::Error> for ArtifactOwnerConfigError {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value)
    }
}
