//! Complete world-model probability projection through the bounded HIA entry.
//! Rust admits the original ordered input and validates the reply before exposing it.
//! The quotient, remainder order and unit allocation are produced only by HIA.

use std::collections::BTreeMap;

use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use super::MAX_BRANCHES_PER_STATE_ACTION;
use super::MAX_QUALIFIED_SAMPLES;
use super::Q32_SCALE;
use super::TransitionBranchV1;
use super::WorldModelError;

const HEADER_BYTES: usize = 32;
const WORD_BYTES: usize = 8;
const REPLY_ROW_BYTES: usize = 16;
const WORKSPACE_ROW_BYTES: usize = 24;
const TAIL_BYTES: usize = 16;

pub(super) fn project(
    total: u32,
    counts: BTreeMap<StableId, u32>,
) -> Result<Vec<TransitionBranchV1>, WorldModelError> {
    project_with(
        total,
        counts,
        codex_utils_hia_native::world_model_probabilities,
    )
}

fn encode(total: u32, rows: &[(StableId, u32)]) -> Result<Vec<u8>, WorldModelError> {
    if total == 0
        || total as usize > MAX_QUALIFIED_SAMPLES
        || rows.is_empty()
        || rows.len() > MAX_BRANCHES_PER_STATE_ACTION
        || rows.len() > total as usize
    {
        return Err(WorldModelError::Arithmetic);
    }
    let mut sum = 0_u64;
    for (index, (state, count)) in rows.iter().enumerate() {
        if *count == 0 || *count > total || (index > 0 && rows[index - 1].0 >= *state) {
            return Err(WorldModelError::Arithmetic);
        }
        sum = sum
            .checked_add(u64::from(*count))
            .ok_or(WorldModelError::Arithmetic)?;
        if sum > u64::from(total) {
            return Err(WorldModelError::Arithmetic);
        }
    }
    if sum != u64::from(total) {
        return Err(WorldModelError::Arithmetic);
    }
    let mut source = Vec::with_capacity(HEADER_BYTES + rows.len() * WORD_BYTES);
    for value in [1, u64::from(total), rows.len() as u64, 0] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for (_, count) in rows {
        source.extend_from_slice(&u64::from(*count).to_le_bytes());
    }
    Ok(source)
}

fn project_with(
    total: u32,
    counts: BTreeMap<StableId, u32>,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Vec<TransitionBranchV1>, WorldModelError> {
    let rows = counts.into_iter().collect::<Vec<_>>();
    let source = encode(total, &rows)?;
    let reply_bytes = HEADER_BYTES + rows.len() * REPLY_ROW_BYTES;
    let workspace_bytes = rows.len() * WORKSPACE_ROW_BYTES;
    let mut output = vec![0xA5; reply_bytes + TAIL_BYTES];
    let mut workspace = vec![0x5A; workspace_bytes + TAIL_BYTES];
    let written =
        invoke(&source, &mut output, &mut workspace).map_err(|_| WorldModelError::Arithmetic)?;
    if written as usize != reply_bytes
        || output[reply_bytes..].iter().any(|byte| *byte != 0xA5)
        || workspace[workspace_bytes..]
            .iter()
            .any(|byte| *byte != 0x5A)
    {
        return Err(WorldModelError::Arithmetic);
    }
    let probabilities = decode(total, &rows, &output[..reply_bytes])?;
    Ok(rows
        .into_iter()
        .zip(probabilities)
        .map(|((next_state_id, count), probability)| TransitionBranchV1 {
            next_state_id,
            count,
            probability,
        })
        .collect())
}

fn priority_before(left: (u64, usize), right: (u64, usize)) -> bool {
    left.0 > right.0 || (left.0 == right.0 && left.1 < right.1)
}

fn decode(
    total: u32,
    rows: &[(StableId, u32)],
    output: &[u8],
) -> Result<Vec<ProbabilityQ32>, WorldModelError> {
    if total == 0
        || total as usize > MAX_QUALIFIED_SAMPLES
        || rows.is_empty()
        || rows.len() > MAX_BRANCHES_PER_STATE_ACTION
        || output.len() != HEADER_BYTES + rows.len() * REPLY_ROW_BYTES
    {
        return Err(WorldModelError::Arithmetic);
    }
    let word = |offset: usize| {
        let mut bytes = [0_u8; WORD_BYTES];
        bytes.copy_from_slice(&output[offset..offset + WORD_BYTES]);
        u64::from_le_bytes(bytes)
    };
    if word(0) != 1 || word(8) != u64::from(total) || word(16) != rows.len() as u64 || word(24) != 0
    {
        return Err(WorldModelError::Arithmetic);
    }

    let mut sum = 0_u64;
    let mut values = Vec::with_capacity(rows.len());
    let mut worst_allocated = None;
    let mut best_unallocated = None;
    for (index, (_, count)) in rows.iter().enumerate() {
        let offset = HEADER_BYTES + index * REPLY_ROW_BYTES;
        if word(offset) != u64::from(*count) {
            return Err(WorldModelError::Arithmetic);
        }
        let probability = word(offset + WORD_BYTES);
        if probability > Q32_SCALE {
            return Err(WorldModelError::Arithmetic);
        }
        sum = sum
            .checked_add(probability)
            .ok_or(WorldModelError::Arithmetic)?;
        if sum > Q32_SCALE {
            return Err(WorldModelError::Arithmetic);
        }

        // This is a linear reply witness check, not a probability producer.
        // It performs no division, sorting or fallback allocation. The signed
        // cross-product difference identifies a native floor/ceil result;
        // the two priority extrema certify that every allocated row precedes
        // every unallocated row, including the original StableId tie order.
        let projected = u128::from(probability) * u128::from(total);
        let numerator = u128::from(*count) * u128::from(Q32_SCALE);
        if projected > numerator {
            let excess = projected - numerator;
            if excess >= u128::from(total) {
                return Err(WorldModelError::Arithmetic);
            }
            let remainder = u64::from(total) - excess as u64;
            let key = (remainder, index);
            if worst_allocated.is_none_or(|prior| priority_before(prior, key)) {
                worst_allocated = Some(key);
            }
        } else {
            let deficit = numerator - projected;
            if deficit >= u128::from(total) {
                return Err(WorldModelError::Arithmetic);
            }
            let key = (deficit as u64, index);
            if best_unallocated.is_none_or(|prior| priority_before(key, prior)) {
                best_unallocated = Some(key);
            }
        }
        values.push(probability);
    }
    if sum != Q32_SCALE
        || worst_allocated
            .zip(best_unallocated)
            .is_some_and(|(allocated, unallocated)| !priority_before(allocated, unallocated))
    {
        return Err(WorldModelError::Arithmetic);
    }
    values
        .into_iter()
        .map(|value| ProbabilityQ32::from_raw(value).map_err(|_| WorldModelError::Arithmetic))
        .collect()
}

#[cfg(test)]
#[path = "world_model_probabilities_native_tests.rs"]
mod tests;
