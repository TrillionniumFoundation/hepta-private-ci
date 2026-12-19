use crate::ObjectiveError;

const PROTOCOL: u64 = 1;
const MAX_TIMESTAMP_BYTES: usize = 27;
const OUTPUT_BYTES: usize = 32;
const MAX_UTC_MICROS: u64 = 253_402_300_799_999_999;

pub(super) fn parse(value: &str) -> Result<Option<u64>, ObjectiveError> {
    let bytes = value.as_bytes();
    let length = u64::try_from(bytes.len()).map_err(|_| ObjectiveError::NativeBoundary)?;
    let prefix_length = bytes.len().min(MAX_TIMESTAMP_BYTES);
    let mut source = [0_u8; 16 + MAX_TIMESTAMP_BYTES];
    source[..8].copy_from_slice(&PROTOCOL.to_le_bytes());
    source[8..16].copy_from_slice(&length.to_le_bytes());
    source[16..16 + prefix_length].copy_from_slice(&bytes[..prefix_length]);
    let mut output = [0_u8; OUTPUT_BYTES];
    let mut workspace = [];
    let written = codex_utils_hia_native::objective_timestamp(
        &source[..16 + prefix_length],
        &mut output,
        &mut workspace,
    )
    .map_err(|_| ObjectiveError::NativeBoundary)?;
    decode_reply(&output, written, length)
}

fn decode_reply(
    output: &[u8],
    written: u32,
    original_length: u64,
) -> Result<Option<u64>, ObjectiveError> {
    if written != OUTPUT_BYTES as u32 || output.len() != OUTPUT_BYTES {
        return Err(ObjectiveError::NativeBoundary);
    }
    let mut words = [0_u64; 4];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(
            bytes
                .try_into()
                .map_err(|_| ObjectiveError::NativeBoundary)?,
        );
    }
    if words[0] != PROTOCOL || words[2] != original_length {
        return Err(ObjectiveError::NativeBoundary);
    }
    match words[1] {
        0 if (original_length == 20 || (22..=27).contains(&original_length))
            && words[3] <= MAX_UTC_MICROS =>
        {
            Ok(Some(words[3]))
        }
        1 if words[3] == 0 => Ok(None),
        _ => Err(ObjectiveError::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "objective_timestamp_native_tests.rs"]
mod tests;
