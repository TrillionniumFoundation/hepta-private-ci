//! Borrowed-ABI ordering of validated generation-bound candidates.
//!
//! The union owner supplies complete identity order; Engram selection supplies
//! weighted-score/identity order, and settled active nodes supply complete node
//! identity order. Each retains its secondary order through original input
//! positions, without shortening identities or score values.

use super::CandidateUnionEntryV1;
use super::MAX_GENERATION_BOUND_CANDIDATES;
use super::RecallErrorV1;

const HEADER_BYTES: usize = 16;
const WORD_BYTES: usize = 8;

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; WORD_BYTES];
    value.copy_from_slice(&bytes[offset..offset + WORD_BYTES]);
    u64::from_le_bytes(value)
}

fn signed_word(bytes: &[u8], offset: usize) -> i64 {
    let mut value = [0; WORD_BYTES];
    value.copy_from_slice(&bytes[offset..offset + WORD_BYTES]);
    i64::from_le_bytes(value)
}

#[cfg(feature = "hia-native")]
pub(super) fn order(entries: &mut [CandidateUnionEntryV1]) -> Result<(), RecallErrorV1> {
    order_with(entries, |source, output, workspace| {
        codex_utils_hia_native::cognitive_learned_order(source, output, workspace)
            .map_err(|_| RecallErrorV1::NativeBoundary)
    })
}

fn order_with(
    entries: &mut [CandidateUnionEntryV1],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, RecallErrorV1>,
) -> Result<(), RecallErrorV1> {
    // The production limit remains 512, even though the existing shared kernel
    // accepts up to 1024 values. Refuse producer drift before allocating frames.
    if entries.len() > MAX_GENERATION_BOUND_CANDIDATES
        || entries.windows(2).any(|pair| {
            (&pair[0].record.record_id, pair[0].record.revision)
                >= (&pair[1].record.record_id, pair[1].record.revision)
        })
    {
        return Err(RecallErrorV1::Arithmetic);
    }
    order_scores_with(entries, |entry| entry.weighted_score.raw(), invoke)
}

/// Orders complete signed values while preserving the owner's input tie order.
#[cfg(feature = "hia-native")]
pub(crate) fn order_admitted_scores<T>(
    rows: &mut [T],
    score: impl Fn(&T) -> i64,
) -> Result<(), RecallErrorV1> {
    order_scores_with(rows, score, |source, output, workspace| {
        codex_utils_hia_native::cognitive_learned_order(source, output, workspace)
            .map_err(|_| RecallErrorV1::NativeBoundary)
    })
}

#[cfg(test)]
pub(crate) fn order_admitted_scores_with<T>(
    rows: &mut [T],
    score: impl Fn(&T) -> i64,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, RecallErrorV1>,
) -> Result<(), RecallErrorV1> {
    order_scores_with(rows, score, invoke)
}

fn order_scores_with<T>(
    rows: &mut [T],
    score: impl Fn(&T) -> i64,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, RecallErrorV1>,
) -> Result<(), RecallErrorV1> {
    if rows.len() > MAX_GENERATION_BOUND_CANDIDATES {
        return Err(RecallErrorV1::Arithmetic);
    }
    let count = rows.len();
    let frame_bytes = HEADER_BYTES + WORD_BYTES * count;
    let mut source = Vec::with_capacity(frame_bytes);
    source.extend_from_slice(&1_u64.to_le_bytes());
    source.extend_from_slice(&(count as u64).to_le_bytes());
    for row in rows.iter() {
        source.extend_from_slice(&score(row).to_le_bytes());
    }
    let mut output = vec![0; frame_bytes];
    let mut workspace = vec![0; WORD_BYTES * count];
    let written = invoke(&source, &mut output, &mut workspace)?;
    if written as usize != frame_bytes
        || word(&output, /*offset*/ 0) != 1
        || word(&output, /*offset*/ 8) != count as u64
    {
        return Err(RecallErrorV1::NativeBoundary);
    }

    // Validate against the exact signed bytes encoded once above. The complete
    // reply must pass before the first swap; a late refusal leaves every row.
    let mut seen = vec![false; count];
    let mut destinations = vec![0; count];
    let mut previous = None;
    for (destination, row) in output[HEADER_BYTES..].chunks_exact(WORD_BYTES).enumerate() {
        let index =
            usize::try_from(word(row, /*offset*/ 0)).map_err(|_| RecallErrorV1::NativeBoundary)?;
        if index >= count || seen[index] {
            return Err(RecallErrorV1::NativeBoundary);
        }
        let score = signed_word(&source, HEADER_BYTES + WORD_BYTES * index);
        if previous.is_some_and(|(previous_score, previous_index)| {
            score > previous_score || (score == previous_score && index <= previous_index)
        }) {
            return Err(RecallErrorV1::NativeBoundary);
        }
        previous = Some((score, index));
        seen[index] = true;
        destinations[index] = destination;
    }
    for index in 0..count {
        while destinations[index] != index {
            let destination = destinations[index];
            rows.swap(index, destination);
            destinations.swap(index, destination);
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "generation_bound_order_native_tests.rs"]
mod tests;
