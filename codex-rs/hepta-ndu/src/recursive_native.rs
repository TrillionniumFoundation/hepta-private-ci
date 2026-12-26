//! Bounded transport for the validated Q32 recursive-utility calculation.
use codex_hepta_types::FixedQ32;

use super::RecursiveUtilityError;
use super::RecursiveUtilityPath;

#[cfg(feature = "hia-native")]
pub(super) fn evaluate(
    path: &RecursiveUtilityPath,
) -> Result<(Vec<FixedQ32>, u32), RecursiveUtilityError> {
    evaluate_with(path, codex_utils_hia_native::ndu_recursive)
}

fn evaluate_with<E>(
    path: &RecursiveUtilityPath,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, E>,
) -> Result<(Vec<FixedQ32>, u32), RecursiveUtilityError> {
    // The public entry validates every original field, in its original order,
    // before this bounded transport is reached.
    let source = encode(path)?;
    let values_bytes = (path.events.len() + 1) * 8;
    let mut output = vec![0xa5; source.len() + values_bytes + 64];
    let mut workspace = vec![0; values_bytes + 24];
    let written = invoke(&source, &mut output, &mut workspace)
        .map_err(|_| RecursiveUtilityError::Arithmetic)?;
    #[cfg(test)]
    let written = tests::observe_reply(written, &mut output);
    decode(path, &source, written, &output)
}

fn encode(path: &RecursiveUtilityPath) -> Result<Vec<u8>, RecursiveUtilityError> {
    if path.events.is_empty() || path.events.len() > 512 {
        return Err(RecursiveUtilityError::Arithmetic);
    }
    let mut source = Vec::with_capacity(64 + path.events.len() * 16);
    for word in [
        1,
        path.events.len() as u64,
        path.terminal.raw() as u64,
        path.lower.raw() as u64,
        path.upper.raw() as u64,
        0,
        0,
        0,
    ] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for event in &path.events {
        source.extend_from_slice(&event.instant.raw().to_le_bytes());
        source.extend_from_slice(&event.discount.raw().to_le_bytes());
    }
    Ok(source)
}

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(value)
}

fn decode(
    path: &RecursiveUtilityPath,
    source: &[u8],
    written: u32,
    output: &[u8],
) -> Result<(Vec<FixedQ32>, u32), RecursiveUtilityError> {
    let count = path.events.len();
    let values_bytes = (count + 1) * 8;
    let values_start = 48 + source.len();
    let values_end = values_start + values_bytes;
    let expected = values_end + 16;
    if output.len() != expected
        || written as usize != expected
        || word(output, 0) != 1
        || word(output, 2) != count as u64
        || word(output, 4) != values_bytes as u64
        || word(output, 5) != source.len() as u64
        || output[48..values_start] != *source
        || output[values_end..] != [0; 16]
    {
        return Err(RecursiveUtilityError::Arithmetic);
    }
    let projection_count = word(output, 3);
    match word(output, 1) {
        0 if projection_count <= count as u64 => {
            let values = output[values_start..values_end]
                .chunks_exact(8)
                .map(|raw| {
                    let mut value = [0; 8];
                    value.copy_from_slice(raw);
                    FixedQ32::from_raw(i64::from_le_bytes(value))
                })
                .collect::<Vec<_>>();
            if values.last() != Some(&path.terminal)
                || values
                    .iter()
                    .any(|value| *value < path.lower || *value > path.upper)
            {
                return Err(RecursiveUtilityError::Arithmetic);
            }
            Ok((values, projection_count as u32))
        }
        _ => Err(RecursiveUtilityError::Arithmetic),
    }
}

#[cfg(test)]
#[path = "recursive_native_tests.rs"]
mod tests;
