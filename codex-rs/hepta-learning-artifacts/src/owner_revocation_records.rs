//! A distinct durable record family for dataset revocation, never Register.

use super::*;
use crate::DatasetRevocationRequest;
use crate::DatasetRevocationSummary;

pub(super) const DIRECTORY: &str = "dataset-revocations-v1";
const MAGIC: &str = "HEPTA-ARTIFACT-DATASET-REVOCATION-CHECKPOINT-V1";

/// Owner-returned record of a persisted revocation and signed registry successor.
/// Public receipt fields alone are not authority; readers verify original CURRENT.
/// This is not source-outbox acknowledgement, erasure, selection or activation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DatasetRevocationPublicationReceiptV1 {
    pub operation_id: StableId,
    pub summary: DatasetRevocationSummary,
    pub registry_receipt: RegistrySnapshotReceipt,
    pub witness_receipt: RegistryHeadWitnessReceipt,
    pub acknowledged_at: u64,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub(super) enum Phase {
    Prepared,
    RegistryDurable,
    WitnessDurable,
    Acknowledged,
}

impl Phase {
    fn code(self) -> u8 {
        match self {
            Self::Prepared => 0,
            Self::RegistryDurable => 1,
            Self::WitnessDurable => 2,
            Self::Acknowledged => 3,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Checkpoint {
    pub(super) phase: Phase,
    pub(super) request: DatasetRevocationRequest,
    pub(super) head: SignedCurrentArtifactHeadV1,
    pub(super) original_writer_lease_digest: Digest32,
    pub(super) registry_receipt: Option<RegistrySnapshotReceipt>,
    pub(super) witness_receipt: Option<RegistryHeadWitnessReceipt>,
    pub(super) acknowledged_at: Option<u64>,
}

impl Checkpoint {
    pub(super) fn intent_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning-artifacts.dataset-revocation-publication.v1".to_vec();
        push_id(&mut bytes, &self.request.operation_id);
        bytes.extend_from_slice(self.request.dataset_digest.as_array());
        bytes.extend_from_slice(self.request.source_revocation_digest.as_array());
        push_id(&mut bytes, &self.request.evaluator_id);
        bytes.extend_from_slice(&self.head.signing_bytes());
        bytes.extend_from_slice(&self.head.signature);
        Digest32::of_bytes(&bytes)
    }

    pub(super) fn path(&self, root: &Path) -> PathBuf {
        let mut key = b"hepta.learning-artifacts.dataset-revocation-operation.v1".to_vec();
        push_id(&mut key, &self.request.operation_id);
        root.join(DIRECTORY).join(format!(
            "{}-{}.revocation",
            Digest32::of_bytes(&key),
            self.phase.code()
        ))
    }

    pub(super) fn persist(&self, root: &Path) -> Result<(), ArtifactOwnerHostError> {
        ensure_real_directory(root, DIRECTORY)?;
        write_create_only_or_exact(&self.path(root), &self.encode())
    }

    fn encode(&self) -> Vec<u8> {
        let registry = self.registry_receipt.map_or_else(
            || "-".to_owned(),
            |value| {
                format!(
                    "{},{},{},{},{}",
                    value.binding,
                    value.head_digest,
                    value.file_digest,
                    value.records,
                    value.encoded_bytes
                )
            },
        );
        let witness = self.witness_receipt.map_or_else(
            || "-".to_owned(),
            |value| {
                format!(
                    "{},{},{},{}",
                    value.binding, value.witness_digest, value.file_digest, value.encoded_bytes
                )
            },
        );
        let acknowledged = self
            .acknowledged_at
            .map_or_else(|| "-".to_owned(), |value| value.to_string());
        let mut bytes = format!(
            "{MAGIC}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{registry}\n{witness}\n{acknowledged}\n",
            self.phase.code(),
            self.intent_digest(),
            self.original_writer_lease_digest,
            self.request.operation_id,
            self.request.dataset_digest,
            self.request.source_revocation_digest,
            self.request.evaluator_id
        )
        .into_bytes();
        bytes.extend_from_slice(&encode_signed_head(&self.head));
        bytes
    }

    fn decode(bytes: &[u8]) -> Result<Self, ArtifactOwnerHostError> {
        let text =
            std::str::from_utf8(bytes).map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?;
        let fields: Vec<_> = text.lines().collect();
        if fields.len() != 24 || fields[0] != MAGIC {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let phase = match fields[1] {
            "0" => Phase::Prepared,
            "1" => Phase::RegistryDurable,
            "2" => Phase::WitnessDurable,
            "3" => Phase::Acknowledged,
            _ => return Err(ArtifactOwnerHostError::CheckpointMismatch),
        };
        let value = Self {
            phase,
            request: DatasetRevocationRequest {
                operation_id: StableId::new(fields[4].to_owned())
                    .map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?,
                dataset_digest: parse_digest(fields[5])?,
                source_revocation_digest: parse_digest(fields[6])?,
                evaluator_id: StableId::new(fields[7].to_owned())
                    .map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?,
            },
            head: decode_signed_head(format!("{}\n", fields[11..].join("\n")).as_bytes())?,
            original_writer_lease_digest: parse_digest(fields[3])?,
            registry_receipt: parse_registry_receipt(fields[8])?,
            witness_receipt: parse_witness_receipt(fields[9])?,
            acknowledged_at: parse_optional_u64(fields[10])?,
        };
        if value.intent_digest() != parse_digest(fields[2])?
            || value.original_writer_lease_digest.is_zero()
            || value.request.dataset_digest.is_zero()
            || value.request.source_revocation_digest.is_zero()
            || (value.phase >= Phase::RegistryDurable) != value.registry_receipt.is_some()
            || (value.phase >= Phase::WitnessDurable) != value.witness_receipt.is_some()
            || (value.phase == Phase::Acknowledged) != value.acknowledged_at.is_some()
            || value.registry_receipt.is_some_and(|receipt| {
                receipt.head_digest != value.head.witness.head_digest
                    || receipt.binding != value.head.binding
                    || receipt.file_digest.is_zero()
                    || receipt.records == 0
                    || receipt.encoded_bytes == 0
            })
            || value.witness_receipt.is_some_and(|receipt| {
                receipt.binding != value.head.binding
                    || receipt.witness_digest.is_zero()
                    || receipt.file_digest.is_zero()
                    || receipt.encoded_bytes == 0
            })
            || value.encode() != bytes
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        Ok(value)
    }
}

/// Scan a bounded new family without changing interpretation of old checkpoints.
pub(super) fn latest(root: &Path) -> Result<Vec<Checkpoint>, ArtifactOwnerHostError> {
    let path = root.join(DIRECTORY);
    let metadata = match fs::symlink_metadata(&path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(Vec::new()),
        Err(error) => return Err(error.into()),
    };
    if metadata.file_type().is_symlink() || !metadata.is_dir() {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let mut groups: BTreeMap<StableId, Vec<Checkpoint>> = BTreeMap::new();
    for (count, entry) in fs::read_dir(path)?.enumerate() {
        if count >= MAX_HEAD_RECORDS * 4 {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        let entry = entry?;
        let value = Checkpoint::decode(&read_small_record(&entry.path(), MAX_SMALL_RECORD_BYTES)?)?;
        if value.path(root) != entry.path() {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        groups
            .entry(value.request.operation_id.clone())
            .or_default()
            .push(value);
    }
    let mut result = Vec::new();
    for mut values in groups.into_values() {
        values.sort_by_key(|value| value.phase);
        for (index, value) in values.iter().enumerate() {
            if usize::from(value.phase.code()) != index {
                return Err(ArtifactOwnerHostError::CheckpointGap);
            }
            if let Some(previous) = index.checked_sub(/*rhs*/ 1).and_then(|at| values.get(at))
                && (previous.intent_digest() != value.intent_digest()
                    || previous.original_writer_lease_digest != value.original_writer_lease_digest
                    || previous
                        .registry_receipt
                        .is_some_and(|receipt| Some(receipt) != value.registry_receipt)
                    || previous
                        .witness_receipt
                        .is_some_and(|receipt| Some(receipt) != value.witness_receipt))
            {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
        }
        result.push(
            values
                .pop()
                .ok_or(ArtifactOwnerHostError::InternalInvariant)?,
        );
    }
    Ok(result)
}

pub(super) fn registry_receipt(
    root: &Path,
    head_digest: Digest32,
    current: Option<&VerifiedCurrentArtifactHeadV1>,
) -> Result<Option<RegistrySnapshotReceipt>, ArtifactOwnerHostError> {
    let mut matched = None;
    for value in latest(root)? {
        let Some(receipt) = value.registry_receipt else {
            continue;
        };
        if receipt.head_digest != head_digest {
            continue;
        }
        if let Some(current) = current
            && (value.head != current.signed
                || value
                    .witness_receipt
                    .is_some_and(|witness| witness.witness_digest != current.witness_digest))
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        if matched.is_some_and(|other| other != receipt) {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        matched = Some(receipt);
    }
    Ok(matched)
}

/// Validate the actual completed files in this independent denial domain.
/// Public checkpoint fields never substitute for the registry or signed witness.
pub(super) fn validate_durable_binding(
    reader: &ArtifactOwnerStoreReader<'_>,
    checkpoint: &Checkpoint,
) -> Result<(), ArtifactOwnerHostError> {
    let head = &checkpoint.head;
    if head.withdrawal_scope_digest != reader.verifier.trust.withdrawal_scope_digest
        || checkpoint.request.evaluator_id != head.witness.signer_id
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let Some(receipt) = checkpoint.registry_receipt else {
        return Ok(());
    };
    let path = reader.registry_snapshot_path(receipt);
    let file = open_owner_file(&path)?;
    let registry = read_registry_snapshot(file.try_clone()?, receipt)?;
    verify_owner_file(&file, &path)?;
    let predecessor = head.witness.predecessor_head_digest;
    let mut prefix = ArtifactRegistry::new();
    for record in registry.records() {
        if prefix.head_digest() == predecessor {
            break;
        }
        prefix.append(record.event.clone())?;
    }
    if prefix.head_digest() != predecessor {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let prepared =
        reader.prepare_registry_dataset_revocation(&prefix, predecessor, &checkpoint.request)?;
    if prepared.summary().appended == 0
        || prepared.summary().after_head != receipt.head_digest
        || receipt.binding != head.binding
        || prepared.registry().snapshot() != registry.snapshot()
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let Some(witness) = checkpoint.witness_receipt else {
        return Ok(());
    };
    let requirement = RegistryHeadRequirementV1 {
        registry_id: reader.verifier.trust.registry_id.clone(),
        minimum_generation: head.witness.generation,
        expected_predecessor_head_digest: predecessor,
        minimum_authority_epoch: reader.verifier.trust.minimum_authority_epoch,
        now: checkpoint
            .acknowledged_at
            .unwrap_or(head.witness.issued_at),
    };
    let verified = reader.verifier.verify_signed_head(
        head,
        &requirement,
        /*require_current_signer*/ false,
    )?;
    if witness.binding != head.binding || witness.witness_digest != verified.witness_digest {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let path = reader.root.join(LearningArtifactOwnerHost::witness_path(
        head.witness.generation,
        witness.witness_digest,
    ));
    let file = open_owner_file(&path)?;
    if read_registry_head_witness(file.try_clone()?, witness, &requirement)? != head.witness {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    verify_owner_file(&file, &path)?;
    if read_small_record(&reader.signed_head_record_path(head), MAX_SMALL_RECORD_BYTES)?
        != encode_signed_head(head)
    {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    Ok(())
}

/// Re-synchronize only the existing exact ACK; never advance an unfinished phase.
pub(super) fn sync_acknowledgement(
    root: &Path,
    checkpoint: &Checkpoint,
) -> Result<(), ArtifactOwnerHostError> {
    if checkpoint.phase != Phase::Acknowledged {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let path = checkpoint.path(root);
    if path.canonicalize()? != path {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let (file, bytes) = open_small_record(&path, MAX_SMALL_RECORD_BYTES)?;
    if bytes != checkpoint.encode() {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    sync_recovered_owner_file(&file, &path)?;
    sync_owner_directory(path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?)?;
    verify_owner_file(&file, &path)?;
    Ok(())
}
