//! Metadata registry for typed cell definitions.
//!
//! A definition receipt records a validated definition and its registry position.
//! It carries DENY_ALL authority and does not select, activate or load an artifact.
//! Signed CURRENT, withdrawal checks and the artifact owner fence remain separate
//! requirements at their existing product boundaries.

use std::collections::BTreeMap;
use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::StableId;

use crate::ArtifactStorageError;

pub const CELL_DEFINITION_REGISTRY_SCHEMA_V1: &str = "hepta.cell-definition-registry.v1";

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

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DefinitionPublicationDispositionV1 {
    Appended,
    IdempotentReplay,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDefinitionRecordV1 {
    pub sequence: LogicalSequence,
    pub predecessor_head_digest: Digest32,
    pub definition: CellDefinitionV2,
    pub definition_digest: Digest32,
    pub event_digest: Digest32,
    pub chain_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDefinitionRegistrySnapshotV1 {
    pub records: Vec<CellDefinitionRecordV1>,
    pub head_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDefinitionPublicationReceiptV1 {
    pub disposition: DefinitionPublicationDispositionV1,
    pub cell_id: StableId,
    pub generation: Generation,
    pub definition_digest: Digest32,
    pub sequence: LogicalSequence,
    pub predecessor_head_digest: Digest32,
    pub head_digest: Digest32,
    pub receipt_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Default)]
pub struct CellDefinitionOwnerV1 {
    records: Vec<CellDefinitionRecordV1>,
    latest: BTreeMap<StableId, CellDefinitionRecordV1>,
}

impl CellDefinitionOwnerV1 {
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    pub fn publish(
        &mut self,
        definition: CellDefinitionV2,
    ) -> Result<CellDefinitionPublicationReceiptV1, ProductionOwnerError> {
        definition
            .validate()
            .map_err(|error| ProductionOwnerError::Definition(error.to_string()))?;
        let definition_digest = definition
            .content_digest()
            .map_err(|error| ProductionOwnerError::Definition(error.to_string()))?;
        if let Some(previous) = self.latest.get(&definition.cell_id) {
            if definition.generation < previous.definition.generation {
                return Err(ProductionOwnerError::GenerationNotAdvanced(
                    definition.cell_id,
                ));
            }
            if definition.generation == previous.definition.generation {
                if definition_digest != previous.definition_digest {
                    return Err(ProductionOwnerError::CellGenerationConflict(
                        definition.cell_id,
                    ));
                }
                return Ok(publication_receipt(
                    DefinitionPublicationDispositionV1::IdempotentReplay,
                    previous,
                ));
            }
        }
        let sequence = LogicalSequence::new(
            u64::try_from(self.records.len())
                .map_err(|_| ProductionOwnerError::InvalidSequence)?
                .checked_add(/*rhs*/ 1)
                .ok_or(ProductionOwnerError::InvalidSequence)?,
        )
        .map_err(|_| ProductionOwnerError::InvalidSequence)?;
        let predecessor_head_digest = self.head_digest();
        let event_digest = digest_definition_event(&definition, definition_digest);
        let chain_digest = digest_chain(predecessor_head_digest, sequence, event_digest);
        let record = CellDefinitionRecordV1 {
            sequence,
            predecessor_head_digest,
            definition,
            definition_digest,
            event_digest,
            chain_digest,
        };
        self.records.push(record.clone());
        self.latest
            .insert(record.definition.cell_id.clone(), record.clone());
        Ok(publication_receipt(
            DefinitionPublicationDispositionV1::Appended,
            &record,
        ))
    }

    #[must_use]
    pub fn head_digest(&self) -> Digest32 {
        self.records
            .last()
            .map_or(Digest32::ZERO, |record| record.chain_digest)
    }

    #[must_use]
    pub fn records(&self) -> &[CellDefinitionRecordV1] {
        &self.records
    }

    #[must_use]
    pub fn latest(&self, cell_id: &StableId) -> Option<&CellDefinitionV2> {
        self.latest.get(cell_id).map(|record| &record.definition)
    }

    #[must_use]
    pub fn snapshot(&self) -> CellDefinitionRegistrySnapshotV1 {
        CellDefinitionRegistrySnapshotV1 {
            records: self.records.clone(),
            head_digest: self.head_digest(),
        }
    }

    pub fn from_snapshot(
        snapshot: CellDefinitionRegistrySnapshotV1,
    ) -> Result<Self, ProductionOwnerError> {
        let mut owner = Self::new();
        for expected in snapshot.records {
            let receipt = owner.publish(expected.definition.clone())?;
            let actual = owner
                .records
                .last()
                .ok_or(ProductionOwnerError::InvalidReceipt)?;
            if receipt.disposition != DefinitionPublicationDispositionV1::Appended
                || actual != &expected
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
        }
        if owner.head_digest() != snapshot.head_digest {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        Ok(owner)
    }
}

fn publication_receipt(
    disposition: DefinitionPublicationDispositionV1,
    record: &CellDefinitionRecordV1,
) -> CellDefinitionPublicationReceiptV1 {
    let mut bytes = b"hepta.cell-definition-publication-receipt.v1".to_vec();
    bytes.extend_from_slice(record.definition.cell_id.as_str().as_bytes());
    bytes.extend_from_slice(&record.definition.generation.get().to_be_bytes());
    bytes.extend_from_slice(record.definition_digest.as_array());
    bytes.extend_from_slice(&record.sequence.get().to_be_bytes());
    bytes.extend_from_slice(record.predecessor_head_digest.as_array());
    bytes.extend_from_slice(record.chain_digest.as_array());
    CellDefinitionPublicationReceiptV1 {
        disposition,
        cell_id: record.definition.cell_id.clone(),
        generation: record.definition.generation,
        definition_digest: record.definition_digest,
        sequence: record.sequence,
        predecessor_head_digest: record.predecessor_head_digest,
        head_digest: record.chain_digest,
        receipt_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn digest_definition_event(definition: &CellDefinitionV2, definition_digest: Digest32) -> Digest32 {
    let mut bytes = CELL_DEFINITION_REGISTRY_SCHEMA_V1.as_bytes().to_vec();
    bytes.extend_from_slice(definition.cell_id.as_str().as_bytes());
    bytes.extend_from_slice(&definition.generation.get().to_be_bytes());
    bytes.extend_from_slice(definition_digest.as_array());
    Digest32::of_bytes(&bytes)
}

fn digest_chain(predecessor: Digest32, sequence: LogicalSequence, event: Digest32) -> Digest32 {
    let mut bytes = b"hepta.cell-definition-chain.v1".to_vec();
    bytes.extend_from_slice(predecessor.as_array());
    bytes.extend_from_slice(&sequence.get().to_be_bytes());
    bytes.extend_from_slice(event.as_array());
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "cell_definition_owner_tests.rs"]
mod tests;
