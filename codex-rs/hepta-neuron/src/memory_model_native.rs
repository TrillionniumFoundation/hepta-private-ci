//! Three bounded HIA phases reusing the original model's numerical arrays.
use super::MAX_BITS;
use super::MAX_HIDDEN;
use super::MAX_INPUTS;
use super::MemoryCellArtifactV1;
use super::MemoryCellModelError;
use super::MemoryCellReadoutV1;
use super::Q12;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_utils_hia_native::NativeAbiError;

const ACCUMULATOR_BIAS: i64 = 1 << 40;
const MAX_DOT_MAGNITUDE: i64 = 512 * Q12 * 32_768;

pub(super) fn transient_buffer_bytes(artifact: &MemoryCellArtifactV1) -> usize {
    (artifact.hidden_width + 1) * std::mem::size_of::<i64>()
}

fn hidden_digest(hidden: &[i64]) -> Digest32 {
    let mut builder = Digest32Builder::default();
    for value in hidden {
        builder.update(&value.to_le_bytes());
    }
    builder.finish()
}

fn encoded_hidden(value: i64) -> bool {
    (0..=Q12).contains(&value) || (61_440..=65_535).contains(&value)
}

pub(super) fn predict(
    artifact: &MemoryCellArtifactV1,
    features: &[i16],
) -> Result<MemoryCellReadoutV1, MemoryCellModelError> {
    // The public shared-slice API must not manufacture an exclusive loan. This
    // one copy belongs to that API; execute borrows its already-owned array.
    if features.len() != artifact.input_dimension
        || features
            .iter()
            .any(|value| !(-Q12..=Q12).contains(&i64::from(*value)))
    {
        return Err(MemoryCellModelError::InvalidInput);
    }
    let mut owned = features.to_vec();
    predict_owned(artifact, &mut owned, |index| features[index])
}

pub(super) fn predict_owned<F>(
    artifact: &MemoryCellArtifactV1,
    features: &mut [i16],
    expected: F,
) -> Result<MemoryCellReadoutV1, MemoryCellModelError>
where
    F: Fn(usize) -> i16,
{
    predict_with(
        artifact,
        features,
        expected,
        codex_utils_hia_native::memory_cell_q12_dot,
        codex_utils_hia_native::memory_cell_q12_clip,
        codex_utils_hia_native::memory_cell_q12_logits,
    )
}

fn predict_with<F, D, C, L>(
    artifact: &MemoryCellArtifactV1,
    features: &mut [i16],
    expected: F,
    dot: D,
    clip: C,
    logits: L,
) -> Result<MemoryCellReadoutV1, MemoryCellModelError>
where
    F: Fn(usize) -> i16,
    D: FnOnce(&[u8], &mut [i64], &mut [i16]) -> Result<u32, NativeAbiError>,
    C: FnOnce(&[u8], &mut [i64]) -> Result<u32, NativeAbiError>,
    L: FnOnce(&[u8], &mut [i64], &mut [i64]) -> Result<u32, NativeAbiError>,
{
    let n = artifact.input_dimension;
    let h = artifact.hidden_width;
    let b = artifact.output_bits;
    if !(1..=MAX_INPUTS).contains(&n)
        || !(1..=MAX_HIDDEN).contains(&h)
        || !(1..=MAX_BITS).contains(&b)
        || artifact.weights.len() != 2 * ((n + 1) * h + (h + 1) * b)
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
    if features
        .iter()
        .enumerate()
        .any(|(index, value)| *value != expected(index))
    {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    let mut hidden = vec![0_i64; h + 1];
    let first_end = n * h * 2;
    let second_start = (n + 1) * h * 2;
    let written = dot(&artifact.weights[..first_end], &mut hidden, features)
        .map_err(|_| MemoryCellModelError::NativeBoundary)?;
    if written as usize != std::mem::size_of_val(hidden.as_slice())
        || hidden[h] != 0
        || hidden[..h].iter().any(|value| {
            !(ACCUMULATOR_BIAS - MAX_DOT_MAGNITUDE..=ACCUMULATOR_BIAS + MAX_DOT_MAGNITUDE)
                .contains(value)
        })
        || features
            .iter()
            .enumerate()
            .any(|(index, value)| *value != expected(index))
    {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    let written = clip(&artifact.weights[first_end..second_start], &mut hidden)
        .map_err(|_| MemoryCellModelError::NativeBoundary)?;
    if written as usize != std::mem::size_of_val(hidden.as_slice())
        || hidden[h] != Q12
        || hidden[..h].iter().any(|value| !encoded_hidden(*value))
    {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    // Retain only hash state, not a duplicate numerical array. The raw ABI gate
    // separately compares the preserved activation bytes exactly.
    let before = hidden_digest(&hidden[..h]);
    let mut logits_q24 = vec![0_i64; b];
    let written = logits(
        &artifact.weights[second_start..],
        &mut logits_q24,
        &mut hidden,
    )
    .map_err(|_| MemoryCellModelError::NativeBoundary)?;
    if written as usize != std::mem::size_of_val(logits_q24.as_slice())
        || hidden_digest(&hidden[..h]) != before
    {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    let reported_value =
        u32::try_from(hidden[h]).map_err(|_| MemoryCellModelError::NativeBoundary)?;
    let maximum_magnitude = ((h + 1) as u64) * (Q12 as u64) * 32_768;
    let mut value = 0_u32;
    for (bit, logit) in logits_q24.iter().enumerate() {
        if logit.unsigned_abs() > maximum_magnitude {
            return Err(MemoryCellModelError::NativeBoundary);
        }
        if *logit >= 0 {
            value |= 1_u32 << bit;
        }
    }
    if value != reported_value {
        return Err(MemoryCellModelError::NativeBoundary);
    }
    Ok(MemoryCellReadoutV1 { value, logits_q24 })
}

#[cfg(test)]
#[path = "memory_model_native_tests.rs"]
mod tests;
