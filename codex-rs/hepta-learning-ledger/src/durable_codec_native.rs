//! HIA implementation of the private bounded persistent byte codec.
//! File I/O, core preparation/application, witnesses and JSON remain in Rust.
use crate::DurableLedgerError;
use crate::LedgerAnchor;
use crate::LedgerEvent;
use crate::LedgerRecord;
use crate::LedgerSegmentLimits;
use crate::codec_transport;
use codex_hepta_types::Digest32;
use codex_utils_hia_native::NativeAbiError;

pub(crate) const MAX_EVENT: usize = 64 * 1024;
pub(crate) const FRAME_OVERHEAD: usize = 112;
const WORKSPACE: usize = 69632;

fn event_call(op: u64, input: &[u8]) -> Result<Vec<u8>, DurableLedgerError> {
    let mut control = [0u8; 32];
    control[..8].copy_from_slice(&1u64.to_le_bytes());
    control[8..16].copy_from_slice(&op.to_le_bytes());
    let before = control;
    let mut output = vec![0u8; if op == 0 { MAX_EVENT } else { 262144 }];
    let result = codex_utils_hia_native::learning_ledger_event(input, &mut output, &mut control);
    if control != before {
        return Err(DurableLedgerError::NativeBoundary);
    }
    let n = match result {
        Ok(n) => n as usize,
        Err(NativeAbiError::InvalidRequest) if op == 1 => return Err(DurableLedgerError::Corrupt),
        // The typed transport's scalars/IDs are valid. Encoding refusal means
        // its payload or repeated fields exceed the original 64 KiB frame cap.
        Err(NativeAbiError::InsufficientBuffer) if op == 0 => {
            return Err(DurableLedgerError::Capacity);
        }
        Err(_) => return Err(DurableLedgerError::NativeBoundary),
    };
    if n > output.len() {
        return Err(DurableLedgerError::NativeBoundary);
    }
    output.truncate(n);
    Ok(output)
}

fn envelope(op: u64, input: &[u8], expected: usize) -> Result<Vec<u8>, DurableLedgerError> {
    let mut workspace = vec![0u8; WORKSPACE];
    workspace[..8].copy_from_slice(&1u64.to_le_bytes());
    workspace[8..16].copy_from_slice(&op.to_le_bytes());
    let mut prefix = [0u8; 32];
    prefix.copy_from_slice(&workspace[..32]);
    let mut output = vec![0u8; expected];
    let result =
        codex_utils_hia_native::learning_ledger_envelope(input, &mut output, &mut workspace);
    if workspace[..32] != prefix {
        return Err(DurableLedgerError::NativeBoundary);
    }
    match result {
        Ok(n) if n as usize == expected => Ok(output),
        _ => Err(DurableLedgerError::NativeBoundary),
    }
}

pub(crate) fn encode_frame(record: &LedgerRecord) -> Result<Vec<u8>, DurableLedgerError> {
    let transport =
        codec_transport::encode(&record.event).map_err(|_| DurableLedgerError::Capacity)?;
    let payload = event_call(0, &transport)?;
    let mut input = Vec::with_capacity(72 + payload.len());
    input.extend_from_slice(&record.sequence.get().to_le_bytes());
    input.extend_from_slice(record.predecessor_chain_digest.as_array());
    input.extend_from_slice(record.chain_digest.as_array());
    input.extend_from_slice(&payload);
    envelope(0, &input, payload.len() + FRAME_OVERHEAD)
}

pub(crate) fn decode_event(input: &[u8]) -> Result<LedgerEvent, DurableLedgerError> {
    if input.len() > MAX_EVENT {
        return Err(DurableLedgerError::Corrupt);
    }
    let transport = event_call(1, input)?;
    codec_transport::decode(&transport).map_err(|_| DurableLedgerError::NativeBoundary)
}

pub(crate) fn header_v1(binding: Digest32) -> Result<Vec<u8>, DurableLedgerError> {
    envelope(1, binding.as_array(), 72)
}

pub(crate) fn validate_header_v1(
    binding: Digest32,
    stored: &[u8; 72],
) -> Result<(), DurableLedgerError> {
    let mut input = Vec::with_capacity(104);
    input.extend_from_slice(binding.as_array());
    input.extend_from_slice(stored);
    let result = envelope(6, &input, 8)?;
    match u64::from_le_bytes(
        result
            .as_slice()
            .try_into()
            .map_err(|_| DurableLedgerError::NativeBoundary)?,
    ) {
        0 => Ok(()),
        1 => Err(DurableLedgerError::Corrupt),
        2 => Err(DurableLedgerError::BindingMismatch),
        _ => Err(DurableLedgerError::NativeBoundary),
    }
}

pub(crate) fn checksum_matches(frame: &[u8]) -> Result<bool, DurableLedgerError> {
    let result = envelope(5, frame, 8)?;
    match u64::from_le_bytes(
        result
            .as_slice()
            .try_into()
            .map_err(|_| DurableLedgerError::NativeBoundary)?,
    ) {
        0 => Ok(true),
        1 => Ok(false),
        _ => Err(DurableLedgerError::NativeBoundary),
    }
}

pub(crate) fn frame_size(prefix: &[u8; 8], allow_seal: bool) -> Result<u32, DurableLedgerError> {
    let result = envelope(if allow_seal { 8 } else { 7 }, prefix, 16)?;
    let status = u64::from_le_bytes(
        result[..8]
            .try_into()
            .map_err(|_| DurableLedgerError::NativeBoundary)?,
    );
    if status == 1 {
        return Err(DurableLedgerError::Corrupt);
    }
    if status != 0 {
        return Err(DurableLedgerError::NativeBoundary);
    }
    let n = u64::from_le_bytes(
        result[8..]
            .try_into()
            .map_err(|_| DurableLedgerError::NativeBoundary)?,
    );
    u32::try_from(n).map_err(|_| DurableLedgerError::NativeBoundary)
}

pub(crate) fn header_v2(
    binding: Digest32,
    limits: LedgerSegmentLimits,
    index: usize,
    prior: LedgerAnchor,
) -> Result<Vec<u8>, DurableLedgerError> {
    let mut input = Vec::with_capacity(96);
    input.extend_from_slice(binding.as_array());
    input.extend_from_slice(&(index as u64).to_le_bytes());
    input.extend_from_slice(&prior.sequence.to_le_bytes());
    input.extend_from_slice(prior.chain_digest.as_array());
    input.extend_from_slice(&(limits.records as u64).to_le_bytes());
    input.extend_from_slice(&limits.bytes.to_le_bytes());
    envelope(2, &input, 136)
}

pub(crate) fn footer_v2(
    binding: Digest32,
    index: usize,
    anchor: LedgerAnchor,
) -> Result<Vec<u8>, DurableLedgerError> {
    let mut input = Vec::with_capacity(80);
    input.extend_from_slice(binding.as_array());
    input.extend_from_slice(&(index as u64).to_le_bytes());
    input.extend_from_slice(&anchor.sequence.to_le_bytes());
    input.extend_from_slice(anchor.chain_digest.as_array());
    envelope(3, &input, 80)
}
