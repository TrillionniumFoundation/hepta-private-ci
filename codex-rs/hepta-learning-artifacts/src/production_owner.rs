//! Shared owner-facing contracts for typed cell definitions, CAS payloads and
//! checkpointed cell state.
//!
//! These owners execute against the repository's immutable registry and
//! create-only payload store.  They produce signed, replayable receipts while
//! deliberately carrying no activation, model-invocation or effect authority.
//! Optional host and observer fields bind caller-supplied digests. Their presence
//! is not signature verification of the evidence, physical measurement, current
//! product eligibility, or effect authority. The existing signed CURRENT,
//! withdrawal and final-use boundaries remain responsible for product admission.

use std::collections::BTreeMap;
use std::fs::File;
use std::path::Path;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use ed25519_dalek::VerifyingKey;

use crate::ArtifactRegistry;
use crate::ProductionOwnerError;
use crate::read_candidate_payload;
use crate::write_candidate_payload_beneath;

pub const ARTIFACT_WRITE_RECEIPT_SCHEMA_V1: &str = "hepta.artifact-write-receipt.v1";
pub const ARTIFACT_LOAD_RECEIPT_SCHEMA_V1: &str = "hepta.artifact-load-receipt.v1";
pub const STATE_COMMIT_RECEIPT_SCHEMA_V1: &str = "hepta.state-commit-receipt.v1";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactWriteReceiptV1 {
    pub operation_id: StableId,
    pub artifact_id: StableId,
    pub artifact_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub registry_head_digest: Digest32,
    pub path_digest: Digest32,
    pub owner_id: StableId,
    pub host_evidence_digest: Option<Digest32>,
    pub observer_evidence_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
    pub receipt_digest: Digest32,
    pub signature: [u8; 64],
}

impl ArtifactWriteReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        digest_receipt_fields(
            ARTIFACT_WRITE_RECEIPT_SCHEMA_V1,
            &[
                self.operation_id.as_str().as_bytes(),
                self.artifact_id.as_str().as_bytes(),
                self.artifact_digest.as_array(),
                &self.encoded_size_bytes.to_be_bytes(),
                self.registry_head_digest.as_array(),
                self.path_digest.as_array(),
                self.owner_id.as_str().as_bytes(),
                self.host_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
                self.observer_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
            ],
        )
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.signing_bytes())
    }

    pub fn verify(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        if self.receipt_digest != self.content_digest()
            || self.authority.grants_any()
            || self.host_evidence_digest.is_some_and(Digest32::is_zero)
            || self.observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        key.verify_strict(
            &self.signing_bytes(),
            &Signature::from_bytes(&self.signature),
        )
        .map_err(|_| ProductionOwnerError::SignatureInvalid)
    }

    /// Verify this receipt signature and require distinct, nonzero supplied
    /// evidence digests. Evidence contents, signer independence, current product
    /// eligibility and effect authority are not established by this method.
    pub fn verify_production(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        self.verify(key)?;
        require_production_evidence(self.host_evidence_digest, self.observer_evidence_digest)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactLoadReceiptV1 {
    pub operation_id: StableId,
    pub artifact_id: StableId,
    pub artifact_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub payload_digest: Digest32,
    pub registry_head_digest: Digest32,
    pub path_digest: Digest32,
    pub owner_id: StableId,
    pub host_evidence_digest: Option<Digest32>,
    pub observer_evidence_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
    pub receipt_digest: Digest32,
    pub signature: [u8; 64],
}

impl ArtifactLoadReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        digest_receipt_fields(
            ARTIFACT_LOAD_RECEIPT_SCHEMA_V1,
            &[
                self.operation_id.as_str().as_bytes(),
                self.artifact_id.as_str().as_bytes(),
                self.artifact_digest.as_array(),
                &self.encoded_size_bytes.to_be_bytes(),
                self.payload_digest.as_array(),
                self.registry_head_digest.as_array(),
                self.path_digest.as_array(),
                self.owner_id.as_str().as_bytes(),
                self.host_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
                self.observer_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
            ],
        )
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.signing_bytes())
    }

    pub fn verify(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        if self.receipt_digest != self.content_digest()
            || self.authority.grants_any()
            || self.host_evidence_digest.is_some_and(Digest32::is_zero)
            || self.observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        key.verify_strict(
            &self.signing_bytes(),
            &Signature::from_bytes(&self.signature),
        )
        .map_err(|_| ProductionOwnerError::SignatureInvalid)
    }

    /// Verify this receipt signature and require distinct, nonzero supplied
    /// evidence digests. Evidence contents, signer independence, current product
    /// eligibility and effect authority are not established by this method.
    pub fn verify_production(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        self.verify(key)?;
        require_production_evidence(self.host_evidence_digest, self.observer_evidence_digest)
    }
}

#[derive(Clone, Debug)]
pub struct ArtifactCasOwnerV1 {
    owner_id: StableId,
    signing_key: SigningKey,
}

impl ArtifactCasOwnerV1 {
    pub fn new(owner_id: StableId, signing_key: SigningKey) -> Result<Self, ProductionOwnerError> {
        if owner_id.as_str().is_empty() {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        Ok(Self {
            owner_id,
            signing_key,
        })
    }

    #[allow(clippy::too_many_arguments)]
    pub fn write_candidate(
        &self,
        operation_id: StableId,
        root: impl AsRef<Path>,
        relative: impl AsRef<Path>,
        registry: &ArtifactRegistry,
        artifact_id: &StableId,
        bytes: &[u8],
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<ArtifactWriteReceiptV1, ProductionOwnerError> {
        validate_optional_evidence(host_evidence_digest, observer_evidence_digest)?;
        let digest =
            write_candidate_payload_beneath(root, &relative, registry, artifact_id, bytes)?;
        let manifest = registry
            .manifest(artifact_id)
            .ok_or_else(|| ProductionOwnerError::ArtifactUnavailable(artifact_id.clone()))?;
        let mut receipt = ArtifactWriteReceiptV1 {
            operation_id,
            artifact_id: artifact_id.clone(),
            artifact_digest: digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
            registry_head_digest: registry.snapshot().head_digest,
            path_digest: path_digest(relative),
            owner_id: self.owner_id.clone(),
            host_evidence_digest,
            observer_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.signature = self.signing_key.sign(&receipt.signing_bytes()).to_bytes();
        Ok(receipt)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn load_candidate(
        &self,
        operation_id: StableId,
        file: File,
        registry: &ArtifactRegistry,
        artifact_id: &StableId,
        expected_write: &ArtifactWriteReceiptV1,
        relative: impl AsRef<Path>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<(Vec<u8>, ArtifactLoadReceiptV1), ProductionOwnerError> {
        validate_optional_evidence(host_evidence_digest, observer_evidence_digest)?;
        expected_write.verify(&self.signing_key.verifying_key())?;
        if expected_write.artifact_id != *artifact_id
            || expected_write.path_digest != path_digest(relative)
        {
            return Err(ProductionOwnerError::PayloadMismatch);
        }
        let bytes = read_candidate_payload(file, registry, artifact_id)?;
        let manifest = registry
            .manifest(artifact_id)
            .ok_or_else(|| ProductionOwnerError::ArtifactUnavailable(artifact_id.clone()))?;
        if expected_write.artifact_digest != manifest.content_digest
            || expected_write.encoded_size_bytes != bytes.len() as u64
            || Digest32::of_bytes(&bytes) != expected_write.artifact_digest
        {
            return Err(ProductionOwnerError::PayloadMismatch);
        }
        let mut receipt = ArtifactLoadReceiptV1 {
            operation_id,
            artifact_id: artifact_id.clone(),
            artifact_digest: manifest.content_digest,
            encoded_size_bytes: bytes.len() as u64,
            payload_digest: Digest32::of_bytes(&bytes),
            registry_head_digest: registry.snapshot().head_digest,
            path_digest: expected_write.path_digest,
            owner_id: self.owner_id.clone(),
            host_evidence_digest,
            observer_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.signature = self.signing_key.sign(&receipt.signing_bytes()).to_bytes();
        Ok((bytes, receipt))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StateCommitReceiptV1 {
    pub operation_id: StableId,
    pub cell_id: StableId,
    pub generation: Generation,
    pub state_schema_digest: Digest32,
    pub predecessor_state_digest: Digest32,
    pub state_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub sequence: LogicalSequence,
    pub owner_id: StableId,
    pub host_evidence_digest: Option<Digest32>,
    pub observer_evidence_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
    pub receipt_digest: Digest32,
    pub signature: [u8; 64],
}

impl StateCommitReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        digest_receipt_fields(
            STATE_COMMIT_RECEIPT_SCHEMA_V1,
            &[
                self.operation_id.as_str().as_bytes(),
                self.cell_id.as_str().as_bytes(),
                &self.generation.get().to_be_bytes(),
                self.state_schema_digest.as_array(),
                self.predecessor_state_digest.as_array(),
                self.state_digest.as_array(),
                &self.encoded_size_bytes.to_be_bytes(),
                &self.sequence.get().to_be_bytes(),
                self.owner_id.as_str().as_bytes(),
                self.host_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
                self.observer_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
            ],
        )
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.signing_bytes())
    }

    pub fn verify(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        if self.receipt_digest != self.content_digest()
            || self.authority.grants_any()
            || self.state_schema_digest.is_zero()
            || self.state_digest.is_zero()
            || self.encoded_size_bytes == 0
            || self.host_evidence_digest.is_some_and(Digest32::is_zero)
            || self.observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        key.verify_strict(
            &self.signing_bytes(),
            &Signature::from_bytes(&self.signature),
        )
        .map_err(|_| ProductionOwnerError::SignatureInvalid)
    }

    /// Verify this receipt signature and require distinct, nonzero supplied
    /// evidence digests. Evidence contents, signer independence, current product
    /// eligibility and effect authority are not established by this method.
    pub fn verify_production(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        self.verify(key)?;
        require_production_evidence(self.host_evidence_digest, self.observer_evidence_digest)
    }
}

/// Signed retirement witness for a state domain.  A tombstone is durable
/// owner state; it is not inferred from an in-memory phase transition.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StateTombstoneReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub reason_digest: Digest32,
    pub owner_id: StableId,
    pub host_evidence_digest: Option<Digest32>,
    pub observer_evidence_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
    pub receipt_digest: Digest32,
    pub signature: [u8; 64],
}

impl StateTombstoneReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        digest_receipt_fields(
            "hepta.state-tombstone-receipt.v1",
            &[
                self.cell_id.as_str().as_bytes(),
                &self.generation.get().to_be_bytes(),
                self.reason_digest.as_array(),
                self.owner_id.as_str().as_bytes(),
                self.host_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
                self.observer_evidence_digest
                    .map_or(Digest32::ZERO, |value| value)
                    .as_array(),
            ],
        )
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.signing_bytes())
    }

    pub fn verify(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        if self.receipt_digest != self.content_digest()
            || self.cell_id.as_str().is_empty()
            || self.reason_digest.is_zero()
            || self.owner_id.as_str().is_empty()
            || self.authority.grants_any()
            || self.host_evidence_digest.is_some_and(Digest32::is_zero)
            || self.observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        key.verify_strict(
            &self.signing_bytes(),
            &Signature::from_bytes(&self.signature),
        )
        .map_err(|_| ProductionOwnerError::SignatureInvalid)
    }

    /// Verify this receipt signature and require distinct, nonzero supplied
    /// evidence digests. Evidence contents, signer independence, current product
    /// eligibility and effect authority are not established by this method.
    pub fn verify_production(&self, key: &VerifyingKey) -> Result<(), ProductionOwnerError> {
        self.verify(key)?;
        require_production_evidence(self.host_evidence_digest, self.observer_evidence_digest)
    }
}

#[derive(Clone, Debug)]
struct StateEntryV1 {
    receipt: StateCommitReceiptV1,
    bytes: Vec<u8>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StateCheckpointSnapshotV1 {
    pub entries: Vec<(StateCommitReceiptV1, Vec<u8>)>,
    pub tombstones: Vec<StateTombstoneReceiptV1>,
    /// The active head is separate from append-only history.  Rollback moves
    /// this pointer to an existing predecessor while retaining every receipt
    /// so sequence numbers, signatures and tombstone evidence cannot be
    /// reused after a restart. This V1 pointer identifies content, not a
    /// particular receipt. If identical bytes occur at multiple generations,
    /// admission retains the highest matching generation as its safe floor.
    pub active_heads: Vec<(StableId, Digest32)>,
}

#[derive(Clone, Debug)]
pub struct StateCheckpointOwnerV1 {
    owner_id: StableId,
    signing_key: SigningKey,
    entries: BTreeMap<StableId, Vec<StateEntryV1>>,
    tombstones: BTreeMap<StableId, StateTombstoneReceiptV1>,
    active_heads: BTreeMap<StableId, Digest32>,
}

impl StateCheckpointOwnerV1 {
    pub fn new(owner_id: StableId, signing_key: SigningKey) -> Result<Self, ProductionOwnerError> {
        if owner_id.as_str().is_empty() {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        Ok(Self {
            owner_id,
            signing_key,
            entries: BTreeMap::new(),
            tombstones: BTreeMap::new(),
            active_heads: BTreeMap::new(),
        })
    }

    #[allow(clippy::too_many_arguments)]
    pub fn commit(
        &mut self,
        operation_id: StableId,
        cell_id: StableId,
        generation: Generation,
        state_schema_digest: Digest32,
        predecessor_state_digest: Digest32,
        bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, ProductionOwnerError> {
        validate_optional_evidence(host_evidence_digest, observer_evidence_digest)?;
        if state_schema_digest.is_zero() || bytes.is_empty() {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        if self.tombstones.contains_key(&cell_id) {
            return Err(ProductionOwnerError::StateTombstoned(cell_id));
        }
        let history = self.entries.entry(cell_id.clone()).or_default();
        if let Some(existing) = history
            .iter()
            .find(|entry| entry.receipt.operation_id == operation_id)
        {
            if existing.bytes == bytes
                && existing.receipt.generation == generation
                && existing.receipt.state_schema_digest == state_schema_digest
                && existing.receipt.predecessor_state_digest == predecessor_state_digest
                && existing.receipt.host_evidence_digest == host_evidence_digest
                && existing.receipt.observer_evidence_digest == observer_evidence_digest
            {
                return Ok(existing.receipt.clone());
            }
            return Err(ProductionOwnerError::StateConflict(cell_id));
        }
        let active_head = self
            .active_heads
            .get(&cell_id)
            .copied()
            .or_else(|| history.last().map(|entry| entry.receipt.state_digest));
        if let Some(active_head) = active_head {
            let active_generation = history
                .iter()
                .filter(|entry| entry.receipt.state_digest == active_head)
                .map(|entry| entry.receipt.generation)
                .max()
                .ok_or(ProductionOwnerError::StateConflict(cell_id.clone()))?;
            if predecessor_state_digest != active_head || generation < active_generation {
                return Err(ProductionOwnerError::StateConflict(cell_id));
            }
        } else if !predecessor_state_digest.is_zero() {
            return Err(ProductionOwnerError::StateConflict(cell_id));
        }
        let sequence = LogicalSequence::new(
            u64::try_from(history.len())
                .map_err(|_| ProductionOwnerError::InvalidSequence)?
                .checked_add(1)
                .ok_or(ProductionOwnerError::InvalidSequence)?,
        )
        .map_err(|_| ProductionOwnerError::InvalidSequence)?;
        let mut receipt = StateCommitReceiptV1 {
            operation_id,
            cell_id,
            generation,
            state_schema_digest,
            predecessor_state_digest,
            state_digest: Digest32::of_bytes(&bytes),
            encoded_size_bytes: bytes.len() as u64,
            sequence,
            owner_id: self.owner_id.clone(),
            host_evidence_digest,
            observer_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.signature = self.signing_key.sign(&receipt.signing_bytes()).to_bytes();
        history.push(StateEntryV1 {
            receipt: receipt.clone(),
            bytes,
        });
        self.active_heads
            .insert(receipt.cell_id.clone(), receipt.state_digest);
        Ok(receipt)
    }

    pub fn reload(
        &self,
        cell_id: &StableId,
        receipt: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, ProductionOwnerError> {
        receipt.verify(&self.signing_key.verifying_key())?;
        let entry = self
            .entries
            .get(cell_id)
            .and_then(|history| history.iter().find(|entry| entry.receipt == *receipt))
            .ok_or_else(|| ProductionOwnerError::StateNotFound(cell_id.clone()))?;
        if Digest32::of_bytes(&entry.bytes) != receipt.state_digest
            || entry.bytes.len() as u64 != receipt.encoded_size_bytes
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        Ok(entry.bytes.clone())
    }

    pub fn rollback(
        &mut self,
        cell_id: &StableId,
        target: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, ProductionOwnerError> {
        target.verify(&self.signing_key.verifying_key())?;
        let history = self
            .entries
            .get_mut(cell_id)
            .ok_or_else(|| ProductionOwnerError::StateNotFound(cell_id.clone()))?;
        let target_index = history
            .iter()
            .position(|entry| entry.receipt == *target)
            .ok_or_else(|| ProductionOwnerError::StateNotFound(cell_id.clone()))?;
        let bytes = history[target_index].bytes.clone();
        self.active_heads
            .insert(cell_id.clone(), target.state_digest);
        Ok(bytes)
    }

    pub fn tombstone(
        &mut self,
        cell_id: StableId,
        generation: Generation,
        reason_digest: Digest32,
    ) -> Result<StateTombstoneReceiptV1, ProductionOwnerError> {
        self.tombstone_with_evidence(cell_id, generation, reason_digest, None, None)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn tombstone_with_evidence(
        &mut self,
        cell_id: StableId,
        generation: Generation,
        reason_digest: Digest32,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateTombstoneReceiptV1, ProductionOwnerError> {
        validate_optional_evidence(host_evidence_digest, observer_evidence_digest)?;
        if reason_digest.is_zero() || !self.entries.contains_key(&cell_id) {
            return Err(ProductionOwnerError::StateNotFound(cell_id));
        }
        if self.tombstones.contains_key(&cell_id) {
            return Err(ProductionOwnerError::StateTombstoned(cell_id));
        }
        let mut receipt = StateTombstoneReceiptV1 {
            cell_id: cell_id.clone(),
            generation,
            reason_digest,
            owner_id: self.owner_id.clone(),
            host_evidence_digest,
            observer_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.signature = self.signing_key.sign(&receipt.signing_bytes()).to_bytes();
        self.tombstones.insert(cell_id, receipt.clone());
        Ok(receipt)
    }

    #[must_use]
    pub fn snapshot(&self) -> StateCheckpointSnapshotV1 {
        let entries = self
            .entries
            .values()
            .flat_map(|history| {
                history
                    .iter()
                    .map(|entry| (entry.receipt.clone(), entry.bytes.clone()))
            })
            .collect();
        let tombstones = self.tombstones.values().cloned().collect();
        let active_heads = self
            .active_heads
            .iter()
            .map(|(cell_id, digest)| (cell_id.clone(), *digest))
            .collect();
        StateCheckpointSnapshotV1 {
            entries,
            tombstones,
            active_heads,
        }
    }

    pub fn from_snapshot(
        snapshot: StateCheckpointSnapshotV1,
        owner_id: StableId,
        signing_key: SigningKey,
    ) -> Result<Self, ProductionOwnerError> {
        let expected_active_heads = snapshot.active_heads.clone();
        let mut owner = Self::new(owner_id, signing_key)?;
        for (receipt, bytes) in snapshot.entries {
            let receipt: StateCommitReceiptV1 = receipt;
            receipt.verify(&owner.signing_key.verifying_key())?;
            if receipt.owner_id != owner.owner_id {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            if Digest32::of_bytes(&bytes) != receipt.state_digest
                || bytes.len() as u64 != receipt.encoded_size_bytes
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            let history = owner.entries.entry(receipt.cell_id.clone()).or_default();
            let expected_sequence = u64::try_from(history.len())
                .ok()
                .and_then(|length| length.checked_add(/*rhs*/ 1))
                .ok_or(ProductionOwnerError::InvalidSequence)?;
            if receipt.sequence.get() != expected_sequence
                || history
                    .iter()
                    .any(|entry| entry.receipt.operation_id == receipt.operation_id)
                || (history.is_empty() && !receipt.predecessor_state_digest.is_zero())
                || (!history.is_empty()
                    && history
                        .iter()
                        .filter(|entry| {
                            entry.receipt.state_digest == receipt.predecessor_state_digest
                        })
                        .map(|entry| entry.receipt.generation)
                        .max()
                        .is_none_or(|generation| generation > receipt.generation))
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            history.push(StateEntryV1 { receipt, bytes });
        }
        if owner
            .entries
            .keys()
            .any(|cell_id| !expected_active_heads.iter().any(|(id, _)| id == cell_id))
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        for receipt in snapshot.tombstones {
            receipt.verify(&owner.signing_key.verifying_key())?;
            if receipt.owner_id != owner.owner_id
                || receipt.reason_digest.is_zero()
                || !owner.entries.contains_key(&receipt.cell_id)
                || owner.tombstones.contains_key(&receipt.cell_id)
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            owner.tombstones.insert(receipt.cell_id.clone(), receipt);
        }
        for (cell_id, active_head) in snapshot.active_heads {
            if owner.active_heads.contains_key(&cell_id) {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            let history = owner
                .entries
                .get(&cell_id)
                .ok_or(ProductionOwnerError::InvalidReceipt)?;
            if !history
                .iter()
                .any(|entry| entry.receipt.state_digest == active_head)
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            owner.active_heads.insert(cell_id, active_head);
        }
        Ok(owner)
    }
}

fn path_digest(path: impl AsRef<Path>) -> Digest32 {
    Digest32::of_bytes(path.as_ref().to_string_lossy().as_bytes())
}

fn digest_receipt_fields(domain: &str, fields: &[&[u8]]) -> Vec<u8> {
    let mut bytes = domain.as_bytes().to_vec();
    for field in fields {
        bytes.extend_from_slice(&(field.len() as u64).to_be_bytes());
        bytes.extend_from_slice(field);
    }
    bytes
}

fn validate_optional_evidence(
    host: Option<Digest32>,
    observer: Option<Digest32>,
) -> Result<(), ProductionOwnerError> {
    if host.is_some_and(Digest32::is_zero) || observer.is_some_and(Digest32::is_zero) {
        return Err(ProductionOwnerError::InvalidReceipt);
    }
    Ok(())
}

fn require_production_evidence(
    host: Option<Digest32>,
    observer: Option<Digest32>,
) -> Result<(), ProductionOwnerError> {
    let (Some(host), Some(observer)) = (host, observer) else {
        return Err(ProductionOwnerError::InvalidReceipt);
    };
    if host.is_zero() || observer.is_zero() || host == observer {
        return Err(ProductionOwnerError::InvalidReceipt);
    }
    Ok(())
}

#[cfg(test)]
#[path = "production_owner_tests.rs"]
mod tests;
