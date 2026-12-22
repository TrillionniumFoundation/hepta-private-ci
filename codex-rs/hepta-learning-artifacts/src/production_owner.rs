//! Shared owner-facing contracts for typed cell definitions, CAS payloads and
//! checkpointed cell state.
//!
//! These owners execute against the repository's immutable registry and
//! create-only payload store.  They produce signed, replayable receipts while
//! deliberately carrying no activation, model-invocation or effect authority.
//! Host and independent-observer evidence is optional at this layer: a receipt
//! without both bindings is a source qualification witness, never a production
//! qualification.

use std::error::Error;
use std::fmt;
use codex_hepta_types::StableId;
use crate::ArtifactStorageError;

#[path = "production_definition.rs"]
mod definition;
#[path = "production_receipts.rs"]
mod receipts;
#[path = "production_cas.rs"]
mod cas;
#[path = "production_state.rs"]
mod state;

pub use definition::CellDefinitionOwnerV1;
pub use definition::CellDefinitionPublicationReceiptV1;
pub use definition::CellDefinitionRecordV1;
pub use definition::CellDefinitionRegistrySnapshotV1;
pub use definition::DefinitionPublicationDispositionV1;
pub use receipts::ArtifactLoadReceiptV1;
pub use receipts::ArtifactWriteReceiptV1;
pub use receipts::StateCommitReceiptV1;
pub use receipts::StateTombstoneReceiptV1;
pub use cas::ArtifactCasLatencySnapshotV1;
pub use cas::ArtifactCasOwnerV1;
pub use state::StateCheckpointOwnerV1;
pub use state::StateCheckpointSnapshotV1;

pub const CELL_DEFINITION_REGISTRY_SCHEMA_V1: &str = "hepta.cell-definition-registry.v1";
pub const ARTIFACT_WRITE_RECEIPT_SCHEMA_V1: &str = "hepta.artifact-write-receipt.v1";
pub const ARTIFACT_LOAD_RECEIPT_SCHEMA_V1: &str = "hepta.artifact-load-receipt.v1";
pub const STATE_COMMIT_RECEIPT_SCHEMA_V1: &str = "hepta.state-commit-receipt.v1";

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ProductionOwnerError {
    Definition(String),
    CellGenerationConflict(StableId),
    GenerationNotAdvanced(StableId),
    InvalidSequence,
    InvalidReceipt,
    Artifact(ArtifactStorageError),
    ArtifactUnavailable(StableId),
    PayloadMismatch,
    StateConflict(StableId),
    StateTombstoned(StableId),
    StateNotFound(StableId),
    SignatureInvalid,
}

impl fmt::Display for ProductionOwnerError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for ProductionOwnerError {}

impl From<ArtifactStorageError> for ProductionOwnerError {
    fn from(error: ArtifactStorageError) -> Self {
        Self::Artifact(error)
    }
}

#[cfg(test)]
#[path = "production_owner_tests.rs"]
mod tests;
