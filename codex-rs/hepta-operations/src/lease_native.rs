//! Borrowed native entry for the existing transaction-local lease predicate.

use codex_hepta_types::StableId;

use crate::DispatchClaim;
use crate::DurableOperationError;
use crate::DurableOutboxState;
use crate::OutboxStatusV1;
use crate::StandaloneSqliteOperationIntentV1;

const HEADER_BYTES: usize = 160;
const MAX_REQUEST_BYTES: usize = 1522;
const REPLY_BYTES: usize = 32;

#[cfg(feature = "hia-native")]
pub(crate) fn validate(
    status: &OutboxStatusV1,
    claim: &DispatchClaim,
    now: i64,
) -> Result<(), DurableOperationError> {
    let source = encode(status, claim, now)?;
    let mut output = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::operations_lease_snapshot(&source, &mut output, &mut [])
        .map_err(|_| DurableOperationError::NativeBoundary)?;
    decode_reply(&output, written, now, source.len())
}

fn encode(
    status: &OutboxStatusV1,
    claim: &DispatchClaim,
    now: i64,
) -> Result<Vec<u8>, DurableOperationError> {
    let mut source = vec![0_u8; HEADER_BYTES];
    let status_worker = status
        .worker_id
        .as_ref()
        .map(StableId::as_str)
        .unwrap_or("");
    let claim_worker = claim.worker_id.as_str();
    source.extend_from_slice(status_worker.as_bytes());
    source.extend_from_slice(claim_worker.as_bytes());
    let status_start = source.len();
    push_intent(&mut source, &status.intent)?;
    let claim_start = source.len();
    push_intent(&mut source, &claim.intent)?;
    let state = match status.state {
        DurableOutboxState::Queued => 0,
        DurableOutboxState::Leased => 1,
        DurableOutboxState::Acknowledged => 2,
        DurableOutboxState::Indeterminate => 3,
        DurableOutboxState::Quarantined => 4,
    };
    let words = [
        1,
        1,
        u64::from_le_bytes(now.to_le_bytes()),
        status.updated_at_unix_ms,
        state,
        status.fence,
        claim.fence,
        u64::from(status.attempts),
        u64::from(claim.attempts),
        u64::from(status.lease_until_unix_ms.is_some()),
        status.lease_until_unix_ms.unwrap_or(0),
        claim.expires_at_unix_ms,
        status.intent.owner_generation.get(),
        claim.intent.owner_generation.get(),
        claim.owner_generation.get(),
        u64::from(status.worker_id.is_some()),
        status_worker.len() as u64,
        claim_worker.len() as u64,
        (claim_start - status_start) as u64,
        (source.len() - claim_start) as u64,
    ];
    if source.len() > MAX_REQUEST_BYTES {
        return Err(DurableOperationError::NativeBoundary);
    }
    for (target, word) in source[..HEADER_BYTES].chunks_exact_mut(8).zip(words) {
        target.copy_from_slice(&word.to_le_bytes());
    }
    Ok(source)
}

fn push_id(source: &mut Vec<u8>, id: &StableId) -> Result<(), DurableOperationError> {
    let value = id.as_str().as_bytes();
    let length = u16::try_from(value.len()).map_err(|_| DurableOperationError::NativeBoundary)?;
    source.extend_from_slice(&length.to_le_bytes());
    source.extend_from_slice(value);
    Ok(())
}

fn push_intent(
    source: &mut Vec<u8>,
    intent: &StandaloneSqliteOperationIntentV1,
) -> Result<(), DurableOperationError> {
    push_id(source, &intent.scope_id)?;
    push_id(source, &intent.operation_id)?;
    match intent.expected_predecessor.as_ref() {
        Some(value) => {
            source.push(1);
            push_id(source, value)?;
        }
        None => source.extend_from_slice(&[0, 0, 0]),
    }
    push_id(source, &intent.destination)?;
    source.extend_from_slice(intent.payload_digest.as_array());
    Ok(())
}

fn decode_reply(
    output: &[u8; REPLY_BYTES],
    written: u32,
    now: i64,
    request_bytes: usize,
) -> Result<(), DurableOperationError> {
    if written != REPLY_BYTES as u32 {
        return Err(DurableOperationError::NativeBoundary);
    }
    let mut words = [0_u64; 4];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        let array =
            <[u8; 8]>::try_from(bytes).map_err(|_| DurableOperationError::NativeBoundary)?;
        *word = u64::from_le_bytes(array);
    }
    if words[0] != 1
        || words[2] != u64::from_le_bytes(now.to_le_bytes())
        || words[3] != request_bytes as u64
        || (now < 0) != (words[1] == 3)
    {
        return Err(DurableOperationError::NativeBoundary);
    }
    match words[1] {
        0 => Ok(()),
        1 => Err(DurableOperationError::ClockRollback),
        2 => Err(DurableOperationError::StaleLease),
        3 => Err(DurableOperationError::Corrupt(
            "negative integer".to_owned(),
        )),
        _ => Err(DurableOperationError::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "lease_native_tests.rs"]
mod tests;
