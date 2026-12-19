//! Typed packing and checked replies for the pure HIA Q12 forward kernel.

use codex_utils_hia_native::NativeAbiError;

use super::MAX_BITS;
use super::MAX_HIDDEN;
use super::MAX_INPUTS;
use super::MemoryCellArtifactV1;
use super::MemoryCellModelError;
use super::MemoryCellReadoutV1;
use super::Q12;

struct Layout {
    first_bytes: usize,
    prefix_words: usize,
    workspace_bytes: usize,
    output_bytes: usize,
}

fn layout(artifact: &MemoryCellArtifactV1) -> Layout {
    let n = artifact.input_dimension;
    let h = artifact.hidden_width;
    let b = artifact.output_bits;
    let prefix_words = 8 + n + h + (h + 1) * b;
    Layout {
        first_bytes: n * h * 2,
        prefix_words,
        workspace_bytes: (prefix_words + h + 1 + b) * 8,
        output_bytes: (4 + b) * 8,
    }
}

pub(super) fn transient_buffer_bytes(artifact: &MemoryCellArtifactV1) -> usize {
    let layout = layout(artifact);
    layout.workspace_bytes + layout.output_bytes
}

fn input_words<'a>(
    artifact: &'a MemoryCellArtifactV1,
    features: &'a [i16],
) -> impl Iterator<Item = u64> + 'a {
    let n = artifact.input_dimension;
    let h = artifact.hidden_width;
    let b = artifact.output_bits;
    [
        1,
        n as u64,
        h as u64,
        b as u64,
        (n * h) as u64,
        ((h + 1) * b) as u64,
        0,
        Q12 as u64,
    ]
    .into_iter()
    .chain(features.iter().map(|value| u64::from(*value as u16)))
    .chain(
        artifact.weights[n * h * 2..]
            .chunks_exact(2)
            .map(|pair| u64::from(u16::from_le_bytes([pair[0], pair[1]]))),
    )
}

fn word(bytes: &[u8], index: usize) -> Result<u64, MemoryCellModelError> {
    let start = index
        .checked_mul(8)
        .ok_or(MemoryCellModelError::NativeBoundary)?;
    let end = start
        .checked_add(8)
        .ok_or(MemoryCellModelError::NativeBoundary)?;
    let raw: [u8; 8] = bytes
        .get(start..end)
        .and_then(|slice| slice.try_into().ok())
        .ok_or(MemoryCellModelError::NativeBoundary)?;
    Ok(u64::from_le_bytes(raw))
}

pub(super) fn predict(
    artifact: &MemoryCellArtifactV1,
    features: &[i16],
) -> Result<MemoryCellReadoutV1, MemoryCellModelError> {
    predict_with(artifact, features, codex_utils_hia_native::memory_cell_q12)
}
fn predict_with<F>(
    artifact: &MemoryCellArtifactV1,
    features: &[i16],
    invoke: F,
) -> Result<MemoryCellReadoutV1, MemoryCellModelError>
where
    F: FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
{
    let n = artifact.input_dimension;
    let h = artifact.hidden_width;
    let b = artifact.output_bits;
    if !(1..=MAX_INPUTS).contains(&n)
        || !(1..=MAX_HIDDEN).contains(&h)
        || !(1..=MAX_BITS).contains(&b)
    {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    if features.len() != n
        || features
            .iter()
            .any(|value| !(-Q12..=Q12).contains(&i64::from(*value)))
    {
        return Err(MemoryCellModelError::InvalidInput);
    }
    if artifact.weights.len() != 2 * ((n + 1) * h + (h + 1) * b) {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    let layout = layout(artifact);
    let mut workspace = vec![0_u8; layout.workspace_bytes];
    for (index, value) in input_words(artifact, features).enumerate() {
        workspace[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
    }
    let mut output = vec![0_u8; layout.output_bytes];
    let written = invoke(
        &artifact.weights[..layout.first_bytes],
        &mut output,
        &mut workspace,
    )
    .map_err(|_| MemoryCellModelError::NativeBoundary)?;
    if written as usize != layout.output_bytes {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    for (index, value) in input_words(artifact, features).enumerate() {
        if word(&workspace, index)? != value {
            return Err(MemoryCellModelError::NativeBoundary);
        }
    }
    if word(&output, /*index*/ 0)? != 1
        || word(&output, /*index*/ 1)? != b as u64
        || word(&output, /*index*/ 3)? != 0
    {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    for index in 0..h {
        let raw = word(&workspace, layout.prefix_words + index)?;
        if !(raw <= Q12 as u64 || (61_440..=65_535).contains(&raw)) {
            return Err(MemoryCellModelError::NativeBoundary);
        }
    }
    if word(&workspace, layout.prefix_words + h)? != Q12 as u64 {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    let reported_value = u32::try_from(word(&output, /*index*/ 2)?)
        .map_err(|_| MemoryCellModelError::NativeBoundary)?;
    let maximum_magnitude = ((h + 1) as u64) * (Q12 as u64) * 32_768;
    let mut value = 0_u32;
    let mut logits_q24 = Vec::with_capacity(b);
    for bit in 0..b {
        let raw = word(&output, 4 + bit)?;
        let logit = i64::from_le_bytes(raw.to_le_bytes());
        if logit.unsigned_abs() > maximum_magnitude
            || word(&workspace, layout.prefix_words + h + 1 + bit)? != raw
        {
            return Err(MemoryCellModelError::NativeBoundary);
        }
        if logit >= 0 {
            value |= 1_u32 << bit;
        }
        logits_q24.push(logit);
    }
    if value != reported_value {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    Ok(MemoryCellReadoutV1 { value, logits_q24 })
}

#[cfg(test)]
#[path = "memory_model_native_tests.rs"]
mod tests;
