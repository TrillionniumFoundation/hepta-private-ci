//! Stable diagnostic classes; classification never grants owner authority.

use crate::ArtifactOwnerHostError;
use crate::ArtifactStorageError;
use crate::LearningArtifactOwnerServiceError;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ArtifactOwnerFailureClassV1 {
    IdentityConflict,
    StaleOwner,
    WithdrawalFrontier,
    PersistenceUnknown,
    Capacity,
    RecoveryRequired,
    Draining,
    Busy,
    NotReady,
    InvalidConfiguration,
    CorruptDurableState,
    UnauthorizedOrIntegrity,
    PublicationRejected,
    InternalInvariant,
}

impl ArtifactOwnerFailureClassV1 {
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::IdentityConflict => "identity_conflict",
            Self::StaleOwner => "stale_owner",
            Self::WithdrawalFrontier => "withdrawal_frontier_conflict",
            Self::PersistenceUnknown => "persistence_unknown",
            Self::Capacity => "capacity_exhausted",
            Self::RecoveryRequired => "recovery_required",
            Self::Draining => "draining",
            Self::Busy => "writer_busy",
            Self::NotReady => "not_ready",
            Self::InvalidConfiguration => "invalid_configuration",
            Self::CorruptDurableState => "corrupt_durable_state",
            Self::UnauthorizedOrIntegrity => "unauthorized_or_integrity",
            Self::PublicationRejected => "publication_rejected",
            Self::InternalInvariant => "internal_invariant",
        }
    }
}

impl LearningArtifactOwnerServiceError {
    #[must_use]
    pub fn stable_code(&self) -> &'static str {
        self.failure_class().as_str()
    }

    #[must_use]
    pub fn failure_class(&self) -> ArtifactOwnerFailureClassV1 {
        match self {
            Self::Host(error) => classify_host_error(error),
            Self::Publication(_) | Self::DatasetRevocation(_) => {
                ArtifactOwnerFailureClassV1::PublicationRejected
            }
            Self::ControlIo(_) | Self::WithdrawalDurabilityUnknown => {
                ArtifactOwnerFailureClassV1::PersistenceUnknown
            }
            Self::InvalidConfiguration => ArtifactOwnerFailureClassV1::InvalidConfiguration,
            Self::ClockUnavailable => ArtifactOwnerFailureClassV1::NotReady,
            Self::ClockRegression => ArtifactOwnerFailureClassV1::IdentityConflict,
            Self::WithdrawalFrontierConflict => ArtifactOwnerFailureClassV1::WithdrawalFrontier,
            Self::RecoveryConflict | Self::RecoveryRequired(_) => {
                ArtifactOwnerFailureClassV1::RecoveryRequired
            }
            Self::RequestMismatch | Self::NonMonotonicTime => {
                ArtifactOwnerFailureClassV1::IdentityConflict
            }
            Self::CheckpointShape | Self::CheckpointMismatch => {
                ArtifactOwnerFailureClassV1::CorruptDurableState
            }
            Self::UnexpectedPhase => ArtifactOwnerFailureClassV1::InternalInvariant,
            Self::ShuttingDown => ArtifactOwnerFailureClassV1::Draining,
        }
    }
}

fn classify_host_error(error: &ArtifactOwnerHostError) -> ArtifactOwnerFailureClassV1 {
    match error {
        ArtifactOwnerHostError::Capacity => ArtifactOwnerFailureClassV1::Capacity,
        ArtifactOwnerHostError::Indeterminate
        | ArtifactOwnerHostError::Io(_)
        | ArtifactOwnerHostError::CurrentObservationFence
        | ArtifactOwnerHostError::CurrentObservationUnsettled => {
            ArtifactOwnerFailureClassV1::PersistenceUnknown
        }
        ArtifactOwnerHostError::WriterFenceBusy
        | ArtifactOwnerHostError::CurrentObservationBusy => ArtifactOwnerFailureClassV1::Busy,
        ArtifactOwnerHostError::UnsupportedObservationPlatform => {
            ArtifactOwnerFailureClassV1::InvalidConfiguration
        }
        ArtifactOwnerHostError::SignerContext
        | ArtifactOwnerHostError::SignerRevoked
        | ArtifactOwnerHostError::WriterLeaseContext
        | ArtifactOwnerHostError::CurrentHeadExpired
        | ArtifactOwnerHostError::CurrentHeadRollback => ArtifactOwnerFailureClassV1::StaleOwner,
        ArtifactOwnerHostError::RegistryPredecessorMismatch
        | ArtifactOwnerHostError::CurrentHeadConflict
        | ArtifactOwnerHostError::CurrentHeadFork
        | ArtifactOwnerHostError::IdentityConflict => ArtifactOwnerFailureClassV1::IdentityConflict,
        ArtifactOwnerHostError::CheckpointMissing
        | ArtifactOwnerHostError::CheckpointGap
        | ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(_) => {
            ArtifactOwnerFailureClassV1::RecoveryRequired
        }
        ArtifactOwnerHostError::RetirementMismatch
        | ArtifactOwnerHostError::CurrentClosureMismatch
        | ArtifactOwnerHostError::CheckpointMismatch => {
            ArtifactOwnerFailureClassV1::CorruptDurableState
        }
        ArtifactOwnerHostError::ProvenanceMismatch
        | ArtifactOwnerHostError::ManifestProvenanceMissing
        | ArtifactOwnerHostError::ManifestProvenanceMismatch
        | ArtifactOwnerHostError::DatasetRevocationNoticeMismatch
        | ArtifactOwnerHostError::InvalidTrust
        | ArtifactOwnerHostError::InvalidKey
        | ArtifactOwnerHostError::UnknownSigner
        | ArtifactOwnerHostError::InvalidSignature
        | ArtifactOwnerHostError::CurrentHeadContext
        | ArtifactOwnerHostError::PathBoundary => {
            ArtifactOwnerFailureClassV1::UnauthorizedOrIntegrity
        }
        ArtifactOwnerHostError::Storage(error) => classify_storage_error(*error),
        ArtifactOwnerHostError::PublicationRetired
        | ArtifactOwnerHostError::RetirementNotPermitted
        | ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement
        | ArtifactOwnerHostError::CurrentClosureNotPermitted
        | ArtifactOwnerHostError::ParameterShards(_)
        | ArtifactOwnerHostError::ShardedPayloadRequired
        | ArtifactOwnerHostError::LegacyShardedCheckpoint
        | ArtifactOwnerHostError::Publication(_)
        | ArtifactOwnerHostError::DatasetRevocation(_)
        | ArtifactOwnerHostError::DatasetRevocationNoChange
        | ArtifactOwnerHostError::Registry(_) => ArtifactOwnerFailureClassV1::PublicationRejected,
        ArtifactOwnerHostError::WithdrawalFloorConflict
        | ArtifactOwnerHostError::RetirementFrontierConflict
        | ArtifactOwnerHostError::CurrentClosureFrontierConflict => {
            ArtifactOwnerFailureClassV1::WithdrawalFrontier
        }
        ArtifactOwnerHostError::InternalInvariant => ArtifactOwnerFailureClassV1::InternalInvariant,
    }
}

fn classify_storage_error(error: ArtifactStorageError) -> ArtifactOwnerFailureClassV1 {
    match error {
        ArtifactStorageError::Indeterminate | ArtifactStorageError::Io(_) => {
            ArtifactOwnerFailureClassV1::PersistenceUnknown
        }
        ArtifactStorageError::Busy => ArtifactOwnerFailureClassV1::Busy,
        ArtifactStorageError::Capacity => ArtifactOwnerFailureClassV1::Capacity,
        ArtifactStorageError::Corrupt => ArtifactOwnerFailureClassV1::CorruptDurableState,
        ArtifactStorageError::InvalidBinding
        | ArtifactStorageError::InvalidPath
        | ArtifactStorageError::PathEscape
        | ArtifactStorageError::Unscoped
        | ArtifactStorageError::ScopeMismatch
        | ArtifactStorageError::InvalidReceipt
        | ArtifactStorageError::InvalidHeadWitness
        | ArtifactStorageError::HeadWitnessMismatch
        | ArtifactStorageError::NotRegular
        | ArtifactStorageError::AlreadyExists
        | ArtifactStorageError::Semantic
        | ArtifactStorageError::Unavailable
        | ArtifactStorageError::PayloadMismatch => ArtifactOwnerFailureClassV1::PublicationRejected,
    }
}
