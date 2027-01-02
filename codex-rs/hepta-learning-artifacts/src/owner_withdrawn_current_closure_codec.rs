//! A distinct bounded profile around the original, unchanged evidence codec.

use super::super::codec::decode_current_closure;
use super::super::codec::encode_current_closure;
use super::*;

const MAGIC: &[u8] = b"HEPTA-ARTIFACT-CURRENT-WITHDRAWN-CLOSURE-V1\0";
const CAUSE_BYTES: usize = 8 + 32 + 32;

pub(super) fn encode_withdrawn_current_closure(
    record: &ArtifactWithdrawnCurrentClosureV1,
) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    let evidence = &record.evidence;
    let cause = record.withdrawal;
    if cause.dataset_digest.is_zero()
        || cause.event_digest.is_zero()
        || cause.sequence <= evidence.original_withdrawal_sequence
        || cause.sequence > evidence.closure_withdrawal_sequence
        || !evidence
            .admission
            .validated_manifest
            .manifest
            .source_dataset_digests
            .contains(&cause.dataset_digest)
    {
        return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
    }
    let inner = encode_current_closure(evidence)?;
    let length = MAGIC
        .len()
        .checked_add(CAUSE_BYTES)
        .and_then(|length| length.checked_add(inner.len()))
        .filter(|length| *length <= MAX_SMALL_RECORD_BYTES)
        .ok_or(ArtifactOwnerHostError::Capacity)?;
    let mut bytes = Vec::with_capacity(length);
    bytes.extend_from_slice(MAGIC);
    bytes.extend_from_slice(&cause.sequence.to_be_bytes());
    bytes.extend_from_slice(cause.dataset_digest.as_array());
    bytes.extend_from_slice(cause.event_digest.as_array());
    bytes.extend_from_slice(&inner);
    Ok(bytes)
}

pub(super) fn decode_withdrawn_current_closure(
    bytes: &[u8],
) -> Result<ArtifactWithdrawnCurrentClosureV1, ArtifactOwnerHostError> {
    if bytes.len() > MAX_SMALL_RECORD_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let header = MAGIC.len() + CAUSE_BYTES;
    if bytes.len() < header || !bytes.starts_with(MAGIC) {
        return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
    }
    let cause = &bytes[MAGIC.len()..header];
    let sequence = u64::from_be_bytes(
        cause[..8]
            .try_into()
            .map_err(|_| ArtifactOwnerHostError::CurrentClosureMismatch)?,
    );
    let record = ArtifactWithdrawnCurrentClosureV1 {
        evidence: decode_current_closure(&bytes[header..])?,
        withdrawal: ArtifactCurrentClosureWithdrawalV1 {
            sequence,
            dataset_digest: parse_digest(&encode_hex(&cause[8..40]))?,
            event_digest: parse_digest(&encode_hex(&cause[40..72]))?,
        },
    };
    if encode_withdrawn_current_closure(&record)? != bytes {
        return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
    }
    Ok(record)
}
