//! Canonical revoke-only checkpoints, distinct from registration publication.

use super::*;

const MAGIC: &str = "HEPTA-ARTIFACT-REVOKE-CHECKPOINT-V1";
const EXTENSION: &str = "revoke-checkpoint";

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub(super) enum Phase {
    Prepared,
    RegistryDurable,
    HeadDurable,
    Acknowledged,
}

impl Phase {
    const fn code(self) -> u8 {
        match self {
            Self::Prepared => 0,
            Self::RegistryDurable => 1,
            Self::HeadDurable => 2,
            Self::Acknowledged => 3,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Checkpoint {
    pub request: ArtifactOwnerRevocationRequestV1,
    pub predecessor: SignedCurrentArtifactHeadV1,
    pub previous_receipt: RegistrySnapshotReceipt,
    pub registry_receipt: RegistrySnapshotReceipt,
    pub witness_receipt: RegistryHeadWitnessReceipt,
    pub original_writer_lease_digest: Digest32,
    pub phase: Phase,
    pub acknowledged_at: Option<u64>,
}

impl Checkpoint {
    pub fn path(&self, root: &Path) -> PathBuf {
        root.join("transactions").join(format!(
            "{}-{}.{}",
            Digest32::of_bytes(self.request.change.event_id.as_str().as_bytes()),
            self.phase.code(),
            EXTENSION,
        ))
    }

    pub fn persist(&self, root: &Path) -> Result<(), ArtifactOwnerHostError> {
        let bytes = encode(self);
        if bytes.len() > MAX_SMALL_RECORD_BYTES {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        write_create_only_or_exact(&self.path(root), &bytes)
    }

    pub fn receipt(&self) -> Result<ArtifactOwnerRevocationReceiptV1, ArtifactOwnerHostError> {
        if self.phase != Phase::Acknowledged {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        Ok(ArtifactOwnerRevocationReceiptV1 {
            event_id: self.request.change.event_id.clone(),
            predecessor_head: self.predecessor.witness.head_digest,
            registry_receipt: self.registry_receipt,
            witness_receipt: self.witness_receipt,
            acknowledged_at: self
                .acknowledged_at
                .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    fn same_intent(&self, other: &Self) -> bool {
        self.request == other.request
            && self.predecessor == other.predecessor
            && self.previous_receipt == other.previous_receipt
            && self.registry_receipt == other.registry_receipt
            && self.witness_receipt == other.witness_receipt
            && self.original_writer_lease_digest == other.original_writer_lease_digest
    }
}

fn registry_line(value: RegistrySnapshotReceipt) -> String {
    format!(
        "{},{},{},{},{}",
        value.binding, value.head_digest, value.file_digest, value.records, value.encoded_bytes
    )
}

pub(super) fn encode(value: &Checkpoint) -> Vec<u8> {
    let change = &value.request.change;
    let witness = value.witness_receipt;
    let mut bytes = format!(
        "{MAGIC}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{},{},{},{}\n",
        value.phase.code(),
        value.original_writer_lease_digest,
        value
            .acknowledged_at
            .map_or_else(|| "-".to_owned(), |at| at.to_string()),
        change.event_id,
        change.artifact_id,
        change.evaluator_id,
        change.reason_digest,
        registry_line(value.previous_receipt),
        registry_line(value.registry_receipt),
        witness.binding,
        witness.witness_digest,
        witness.file_digest,
        witness.encoded_bytes,
    )
    .into_bytes();
    bytes.extend_from_slice(&encode_signed_head(&value.predecessor));
    bytes.extend_from_slice(&encode_signed_head(&value.request.signed_current_head));
    bytes
}

fn decode(bytes: &[u8]) -> Result<Checkpoint, ArtifactOwnerHostError> {
    let text =
        std::str::from_utf8(bytes).map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?;
    let rows: Vec<_> = text.lines().collect();
    if rows.len() != 37 || rows[0] != MAGIC {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let phase = match rows[1] {
        "0" => Phase::Prepared,
        "1" => Phase::RegistryDurable,
        "2" => Phase::HeadDurable,
        "3" => Phase::Acknowledged,
        _ => return Err(ArtifactOwnerHostError::CheckpointMismatch),
    };
    let id = |value: &str| {
        StableId::new(value.to_owned()).map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)
    };
    let value = Checkpoint {
        request: ArtifactOwnerRevocationRequestV1 {
            change: StateChange {
                event_id: id(rows[4])?,
                artifact_id: id(rows[5])?,
                evaluator_id: id(rows[6])?,
                reason_digest: parse_digest(rows[7])?,
            },
            signed_current_head: decode_signed_head(
                format!("{}\n", rows[24..37].join("\n")).as_bytes(),
            )?,
        },
        predecessor: decode_signed_head(format!("{}\n", rows[11..24].join("\n")).as_bytes())?,
        previous_receipt: parse_registry_receipt(rows[8])?
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?,
        registry_receipt: parse_registry_receipt(rows[9])?
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?,
        witness_receipt: parse_witness_receipt(rows[10])?
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?,
        original_writer_lease_digest: parse_digest(rows[2])?,
        phase,
        acknowledged_at: parse_optional_u64(rows[3])?,
    };
    if (phase == Phase::Acknowledged) != value.acknowledged_at.is_some()
        || value.original_writer_lease_digest.is_zero()
        || value.acknowledged_at.is_some_and(|at| {
            at < value.request.signed_current_head.witness.issued_at
                || at > value.request.signed_current_head.witness.expires_at
        })
        || encode(&value) != bytes
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    Ok(value)
}

/// Require every immutable phase in order and one complete invariant identity.
pub(super) fn scan(root: &Path) -> Result<Vec<Checkpoint>, ArtifactOwnerHostError> {
    let mut operations: BTreeMap<StableId, BTreeMap<Phase, Checkpoint>> = BTreeMap::new();
    let mut count = 0usize;
    for entry in fs::read_dir(root.join("transactions"))? {
        let entry = entry?;
        let metadata = fs::symlink_metadata(entry.path())?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        if entry.path().extension().and_then(|value| value.to_str()) != Some(EXTENSION) {
            continue;
        }
        count += 1;
        if count > MAX_HEAD_RECORDS * 4 {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        let checkpoint = decode(&read_small_record(&entry.path(), MAX_SMALL_RECORD_BYTES)?)?;
        if checkpoint.path(root) != entry.path() {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let phases = operations
            .entry(checkpoint.request.change.event_id.clone())
            .or_default();
        if phases.insert(checkpoint.phase, checkpoint).is_some() {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
    }
    if operations.len() > MAX_HEAD_RECORDS {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let mut latest = Vec::with_capacity(operations.len());
    for phases in operations.into_values() {
        let mut previous: Option<Checkpoint> = None;
        for (index, checkpoint) in phases.into_values().enumerate() {
            if usize::from(checkpoint.phase.code()) != index {
                return Err(ArtifactOwnerHostError::CheckpointGap);
            }
            if previous
                .as_ref()
                .is_some_and(|value| !value.same_intent(&checkpoint))
            {
                return Err(ArtifactOwnerHostError::IdentityConflict);
            }
            previous = Some(checkpoint);
        }
        latest.push(previous.ok_or(ArtifactOwnerHostError::CheckpointMissing)?);
    }
    if latest
        .iter()
        .filter(|value| value.phase != Phase::Acknowledged)
        .count()
        > 1
    {
        return Err(ArtifactOwnerHostError::Indeterminate);
    }
    Ok(latest)
}
