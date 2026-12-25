use bytes::Buf;
use bytes::Bytes;
use bytes::BytesMut;
use codex_utils_hia_native::NativeAbiError;

use crate::ExecServerError;

const WINDOW: usize = 1_048_576;
const HEADER: usize = 48;
const DESCRIPTOR: usize = 16;
const BATCH: usize = 64;

struct Reply {
    bytes: [u8; HEADER + DESCRIPTOR * BATCH],
    status: u64,
    consumed: usize,
    count: usize,
}

pub(super) fn message_length_prefix(length: usize) -> Result<[u8; 4], ExecServerError> {
    let reply = invoke(/*operation*/ 0, length, &[])?;
    if reply.consumed != 0 || reply.count != 0 || reply.bytes[44..48] != [0_u8; 4] {
        return Err(abi_error(NativeAbiError::InvalidResult(reply.status)));
    }
    match reply.status {
        0 => Ok(reply.bytes[40..44]
            .try_into()
            .expect("fixed Noise length prefix")),
        1 if reply.bytes[40..48] == [0_u8; 8] => Err(ExecServerError::Protocol(
            "Noise relay JSON-RPC message exceeds maximum length".to_string(),
        )),
        value => Err(abi_error(NativeAbiError::InvalidResult(value))),
    }
}

pub(super) fn push(
    buffered: &mut BytesMut,
    plaintext_record: &[u8],
) -> Result<Vec<Bytes>, ExecServerError> {
    let admission = invoke(/*operation*/ 1, plaintext_record.len(), &[])?;
    if admission.consumed != 0 || admission.count != 0 || admission.bytes[40..48] != [0_u8; 8] {
        return Err(abi_error(NativeAbiError::InvalidResult(admission.status)));
    }
    match admission.status {
        0 => {}
        2 => {
            return Err(ExecServerError::Protocol(
                "Noise relay plaintext record exceeds maximum length".to_string(),
            ));
        }
        value => return Err(abi_error(NativeAbiError::InvalidResult(value))),
    }
    buffered.extend_from_slice(plaintext_record);
    let mut messages = Vec::new();
    loop {
        // The HIA entry only reads frame headers. A large opaque payload need
        // not be copied or passed through the bridge's one-MiB borrowed view.
        let reply = invoke(
            /*operation*/ 2,
            buffered.len(),
            &buffered[..buffered.len().min(WINDOW)],
        )?;
        let mut cursor = 0_usize;
        if !matches!(reply.status, 0 | 3 | 4 | 5) || reply.bytes[40..48] != [0_u8; 8] {
            return Err(abi_error(NativeAbiError::InvalidResult(reply.status)));
        }
        for descriptor in
            reply.bytes[HEADER..HEADER + DESCRIPTOR * reply.count].chunks_exact(DESCRIPTOR)
        {
            let start = decode_usize(&descriptor[..8])?;
            let length = decode_usize(&descriptor[8..])?;
            let expected = cursor
                .checked_add(4)
                .ok_or_else(|| abi_error(NativeAbiError::InvalidResult(cursor as u64)))?;
            cursor = start
                .checked_add(length)
                .ok_or_else(|| abi_error(NativeAbiError::InvalidResult(start as u64)))?;
            if start != expected
                || length == 0
                || length > super::MAX_NOISE_JSONRPC_MESSAGE_LEN
                || cursor > buffered.len()
            {
                return Err(abi_error(NativeAbiError::InvalidResult(cursor as u64)));
            }
        }
        if cursor != reply.consumed || (reply.status == 5 && reply.count == 0) {
            return Err(abi_error(NativeAbiError::InvalidResult(
                reply.consumed as u64,
            )));
        }
        for descriptor in
            reply.bytes[HEADER..HEADER + DESCRIPTOR * reply.count].chunks_exact(DESCRIPTOR)
        {
            let length = decode_usize(&descriptor[8..])?;
            buffered.advance(/*cnt*/ 4);
            messages.push(buffered.split_to(length).freeze());
        }
        match reply.status {
            0 => return Ok(messages),
            3 => {
                return Err(ExecServerError::Protocol(
                    "Noise relay JSON-RPC message has invalid length".to_string(),
                ));
            }
            4 => {
                return Err(ExecServerError::Protocol(
                    "Noise relay JSON-RPC reassembly buffer exceeds maximum length".to_string(),
                ));
            }
            5 => {}
            value => return Err(abi_error(NativeAbiError::InvalidResult(value))),
        }
    }
}

fn invoke(operation: u64, length: usize, source: &[u8]) -> Result<Reply, ExecServerError> {
    let mut control = [0_u8; 32];
    for (bytes, word) in control
        .chunks_exact_mut(8)
        .zip([1, operation, length as u64, 0])
    {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    let original_control = control;
    let mut bytes = [0_u8; HEADER + DESCRIPTOR * BATCH];
    let written = codex_utils_hia_native::exec_noise_framing(source, &mut bytes, &mut control)
        .map_err(abi_error)? as usize;
    if control != original_control
        || written < HEADER
        || word(&bytes[..8]) != 1
        || word(&bytes[8..16]) != operation
    {
        return Err(abi_error(NativeAbiError::InvalidResult(written as u64)));
    }
    let status = word(&bytes[16..24]);
    let consumed = decode_usize(&bytes[24..32])?;
    let count = decode_usize(&bytes[32..40])?;
    if count > BATCH || written != HEADER + DESCRIPTOR * count || consumed > length {
        return Err(abi_error(NativeAbiError::InvalidResult(written as u64)));
    }
    Ok(Reply {
        bytes,
        status,
        consumed,
        count,
    })
}

fn word(bytes: &[u8]) -> u64 {
    u64::from_le_bytes(bytes.try_into().expect("fixed Noise framing reply word"))
}

fn decode_usize(bytes: &[u8]) -> Result<usize, ExecServerError> {
    let value = word(bytes);
    usize::try_from(value).map_err(|_| abi_error(NativeAbiError::InvalidResult(value)))
}

fn abi_error(error: NativeAbiError) -> ExecServerError {
    ExecServerError::Protocol(format!("HIA Noise framing ABI failed: {error}"))
}
