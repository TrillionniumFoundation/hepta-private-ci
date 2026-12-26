//! Versioned owner checkpoint encoding. Publication v1 bytes remain unchanged.
use super::*;

pub(super) fn encode_checkpoint(value: &ArtifactOwnerPublicationCheckpointV1) -> Vec<u8> {
    let magic = if value.revocation.is_some() {
        REVOCATION_CHECKPOINT_MAGIC
    } else {
        CHECKPOINT_MAGIC
    };
    let registry = value.registry_receipt.map_or_else(
        || "-".to_owned(),
        |receipt| {
            format!(
                "{},{},{},{},{}",
                receipt.binding,
                receipt.head_digest,
                receipt.file_digest,
                receipt.records,
                receipt.encoded_bytes
            )
        },
    );
    let witness = value.witness_receipt.map_or_else(
        || "-".to_owned(),
        |receipt| {
            format!(
                "{},{},{},{}",
                receipt.binding, receipt.witness_digest, receipt.file_digest, receipt.encoded_bytes
            )
        },
    );
    let mut bytes = format!(
        "{magic}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n{registry}\n{witness}\n{}\n",
        value.operation_id,
        phase_code(value.phase),
        value.intent_digest,
        value.admission_digest,
        value.withdrawal_scope_digest,
        value.withdrawal_head_digest,
        value.expected_registry_predecessor_head,
        value.state_digest,
        value.original_writer_lease_digest,
        value
            .acknowledged_at
            .map_or_else(|| "-".to_owned(), |at| at.to_string()),
    )
    .into_bytes();
    if let Some(revocation) = &value.revocation {
        bytes.extend_from_slice(revocation.encode_suffix().as_bytes());
    }
    bytes
}

pub(super) fn decode_checkpoint(
    bytes: &[u8],
) -> Result<ArtifactOwnerPublicationCheckpointV1, ArtifactOwnerHostError> {
    let text =
        std::str::from_utf8(bytes).map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?;
    let fields = text.lines().collect::<Vec<_>>();
    let revocation = match fields.first().copied() {
        Some(CHECKPOINT_MAGIC) if fields.len() == 13 => None,
        Some(REVOCATION_CHECKPOINT_MAGIC) if fields.len() == 18 => {
            Some(revocation::decode_binding(&fields[13..])?)
        }
        _ => return Err(ArtifactOwnerHostError::CheckpointMismatch),
    };
    let checkpoint = ArtifactOwnerPublicationCheckpointV1 {
        revocation,
        operation_id: StableId::new(fields[1].to_owned())
            .map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?,
        phase: phase_from_code(fields[2])?,
        intent_digest: parse_digest(fields[3])?,
        admission_digest: parse_digest(fields[4])?,
        withdrawal_scope_digest: parse_digest(fields[5])?,
        withdrawal_head_digest: parse_digest(fields[6])?,
        expected_registry_predecessor_head: parse_digest(fields[7])?,
        state_digest: parse_digest(fields[8])?,
        original_writer_lease_digest: parse_digest(fields[9])?,
        registry_receipt: parse_registry_receipt(fields[10])?,
        witness_receipt: parse_witness_receipt(fields[11])?,
        acknowledged_at: parse_optional_u64(fields[12])?,
        authority: AuthorityPosture::DENY_ALL,
    };
    if checkpoint.revocation.is_some() {
        revocation::validate_checkpoint(&checkpoint)?;
    }
    Ok(checkpoint)
}
