//! Transport for the two append decisions; the core retains validation and mutation.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AppendDisposition;
use crate::LedgerError;

const PREPARE_BYTES: usize = 96;
const APPLY_BYTES: usize = 88;
const CONTROL_BYTES: usize = 32;
const RESULT_BYTES: usize = 8;

pub(crate) fn prepare(
    record_count: usize,
    record_limit: usize,
    record_id: &StableId,
    event_digest: Digest32,
    existing: Option<&(Digest32, usize)>,
) -> Result<Option<usize>, LedgerError> {
    let mut source = [0_u8; PREPARE_BYTES];
    word(&mut source, 0, count_word(record_count)?);
    word(&mut source, 8, count_word(record_limit)?);
    source[32..64].copy_from_slice(event_digest.as_array());
    if let Some((digest, position)) = existing {
        word(&mut source, 16, 1);
        word(&mut source, 24, count_word(*position)?);
        source[64..96].copy_from_slice(digest.as_array());
    }
    match invoke(0, &source)? {
        0 => Ok(None),
        1 => existing
            .map(|(_, position)| Some(*position))
            .ok_or(LedgerError::InternalInvariant),
        2 => Err(LedgerError::IdentityConflict(record_id.to_string())),
        3 => Err(LedgerError::InternalInvariant),
        4 => Err(LedgerError::RecordLimitExceeded),
        _ => Err(LedgerError::InternalInvariant),
    }
}

pub(crate) fn apply(
    record_count: usize,
    disposition: AppendDisposition,
    sequence: u64,
    head: Digest32,
    predecessor: Digest32,
) -> Result<bool, LedgerError> {
    let mut source = [0_u8; APPLY_BYTES];
    word(
        &mut source,
        0,
        match disposition {
            AppendDisposition::Appended => 0,
            AppendDisposition::IdempotentReplay => 1,
        },
    );
    word(&mut source, 8, count_word(record_count)?);
    word(&mut source, 16, sequence);
    source[24..56].copy_from_slice(head.as_array());
    source[56..88].copy_from_slice(predecessor.as_array());
    match invoke(1, &source)? {
        0 => Ok(true),
        1 => Ok(false),
        _ => Err(LedgerError::InternalInvariant),
    }
}

fn count_word(value: usize) -> Result<u64, LedgerError> {
    u64::try_from(value).map_err(|_| LedgerError::InternalInvariant)
}

fn word(target: &mut [u8], offset: usize, value: u64) {
    target[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn invoke(operation: u64, source: &[u8]) -> Result<u64, LedgerError> {
    let mut control = [0_u8; CONTROL_BYTES];
    word(&mut control, 0, 1);
    word(&mut control, 8, operation);
    let before = control;
    let mut output = [0_u8; RESULT_BYTES];
    let written = codex_utils_hia_native::learning_ledger_append(source, &mut output, &mut control)
        .map_err(|_| LedgerError::InternalInvariant)?;
    if written != RESULT_BYTES as u32 || control != before {
        return Err(LedgerError::InternalInvariant);
    }
    Ok(u64::from_le_bytes(output))
}
