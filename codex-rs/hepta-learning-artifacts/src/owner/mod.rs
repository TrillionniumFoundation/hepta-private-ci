//! Narrow production-owner composition boundary.
//!
//! The original `LearningArtifactOwnerHost` remains the compatibility owner for
//! the durable artifact protocol. New product composition is split here into
//! bootstrap, capability validation, request transactions, publication
//! coordination, recovery, registry commands and reconciliation. Each layer is
//! independently testable and the filesystem is injected through
//! `OwnerDurableStoreV1` instead of being reopened ad hoc by the transport.

mod bootstrap;
mod capability_store;
mod capability_validation;
mod clock;
mod command_error;
mod durability_qualification;
mod host_metrics;
mod operational_host;
mod publication_coordination;
mod reconciliation;
mod recovery;
mod registry_commands;
mod service_authority;
mod transaction;
mod typed_host_capability;
mod typed_host_requests;

pub use bootstrap::ArtifactOwnerBootstrapConfigV1;
pub use bootstrap::ArtifactOwnerBootstrapV1;
pub use bootstrap::ArtifactOwnerConfigError;
pub use bootstrap::ArtifactOwnerRuntimeConfigV1;
pub use capability_store::CapabilityOwnerDurableStoreV1;
pub use capability_store::OwnerCapabilityStoreProfileV1;
pub use capability_store::owner_capability_store_profile_v1;
pub use capability_validation::ArtifactOwnerActionV1;
pub use capability_validation::ArtifactOwnerCapabilityError;
pub use capability_validation::ArtifactOwnerClientGrantV1;
pub use capability_validation::ArtifactOwnerKeyringV1;
pub use capability_validation::SignedArtifactOwnerRequestV1;
pub use clock::ArtifactOwnerClockV1;
pub use command_error::ArtifactOwnerCommandError;
pub use durability_qualification::DurabilityBoundaryV1;
pub use durability_qualification::DurabilityCaseEvidenceV1;
pub use durability_qualification::DurabilityEvidenceIdentityV1;
pub use durability_qualification::DurabilityFaultV1;
pub use durability_qualification::DurabilityObservationV1;
pub use durability_qualification::DurabilityQualificationErrorV1;
pub use durability_qualification::DurabilityQualificationReportV1;
pub use host_metrics::ArtifactOwnerMetricsV1;
pub use operational_host::ObservedLearningArtifactReferenceHostV1;
pub use publication_coordination::ArtifactOwnerCommandResultV1;
pub use publication_coordination::LearningArtifactReferenceHostV1;
pub use reconciliation::ArtifactOwnerBackupReceiptV1;
pub use reconciliation::ArtifactOwnerReconciliationError;
pub use reconciliation::backup_owner_root_v1;
pub use reconciliation::migrate_owner_root_v1;
pub use reconciliation::restore_owner_root_v1;
pub use recovery::ArtifactOwnerRuntimePhaseV1;
pub use recovery::ArtifactOwnerRuntimeStatusV1;
pub use recovery::ArtifactOwnerStatusError;
pub use registry_commands::ArtifactManifestCommandV1;
pub use registry_commands::ArtifactOwnerCommandDecodeError;
pub use registry_commands::InstallWithdrawalSnapshotCommandV1;
pub use registry_commands::PublishArtifactCommandV1;
pub use service_authority::LEARNING_ARTIFACT_OWNER_SERVICE_AUTHORITY;
pub use transaction::FsOwnerDurableStoreV1;
pub use transaction::OwnerDurableStoreV1;
pub use transaction::OwnerJournalError;
pub use transaction::OwnerRequestDispositionV1;
pub use transaction::OwnerRequestJournalV1;

pub use transaction::OwnerCommandOutcomeV1;
pub use transaction::OwnerStoredResultV1;

pub(crate) use reconciliation::require_restore_complete;
#[cfg(test)]
pub(crate) use reconciliation::restore_owner_root_with_test_boundary;

pub use typed_host_capability::LearningArtifactHostAccessError;
pub use typed_host_capability::LearningArtifactHostAccessPolicyV1;
pub use typed_host_capability::LearningArtifactHostActionV1;
pub use typed_host_capability::SignedLearningArtifactHostCommandV1;
pub use typed_host_capability::TrustedLearningArtifactHostPrincipalV1;
pub use typed_host_capability::VerifiedLearningArtifactHostCommandV1;
pub use typed_host_requests::LEARNING_ARTIFACT_HOST_SCHEMA_VERSION_V1;
pub use typed_host_requests::LearningArtifactBackupManifestV1;
pub use typed_host_requests::LearningArtifactBackupRequestV1;
pub use typed_host_requests::LearningArtifactHostSchemaMigrationRequestV1;
pub use typed_host_requests::LearningArtifactShutdownRequestV1;
pub use typed_host_requests::digest_learning_artifact_access_policy_v1;
pub use typed_host_requests::digest_learning_artifact_backup_request_v1;
pub use typed_host_requests::digest_learning_artifact_current_view_request_v1;
pub use typed_host_requests::digest_learning_artifact_publish_request_v1;
pub use typed_host_requests::digest_learning_artifact_schema_migration_request_v1;
pub use typed_host_requests::digest_learning_artifact_shutdown_request_v1;
pub use typed_host_requests::digest_learning_artifact_withdrawal_frontier_v1;
