//! Final generation-bound union ordering through the existing HIA selector.
//!
//! The caller supplies BTreeMap values in strictly increasing (record ID,
//! revision) order. Stable original-index ties therefore preserve the complete
//! Rust comparator: descending signed Q32 score, ascending ID, then revision.
//! This adapter only frames scores and moves complete, already-admitted entries.

use super::CandidateUnionEntryV1;
use super::MAX_GENERATION_BOUND_CANDIDATES;
use super::RecallErrorV1;

const HEADER_BYTES: usize = 16;
const WORD_BYTES: usize = 8;

pub(super) fn order(
    entries: Vec<CandidateUnionEntryV1>,
) -> Result<Vec<CandidateUnionEntryV1>, RecallErrorV1> {
    if entries.len() > MAX_GENERATION_BOUND_CANDIDATES
        || entries.windows(2).any(|pair| {
            (&pair[0].record.record_id, pair[0].record.revision)
                >= (&pair[1].record.record_id, pair[1].record.revision)
        })
    {
        return Err(RecallErrorV1::NativeBoundary);
    }
    let indices = order_scores(entries.iter().map(|entry| entry.weighted_score.raw()))?;
    let mut remaining = entries.into_iter().map(Some).collect::<Vec<_>>();
    indices
        .into_iter()
        .map(|index| {
            remaining
                .get_mut(index)
                .and_then(Option::take)
                .ok_or(RecallErrorV1::NativeBoundary)
        })
        .collect()
}

fn order_scores(scores: impl ExactSizeIterator<Item = i64>) -> Result<Vec<usize>, RecallErrorV1> {
    let count = scores.len();
    if count > MAX_GENERATION_BOUND_CANDIDATES {
        return Err(RecallErrorV1::NativeBoundary);
    }
    let frame_bytes = HEADER_BYTES + count * WORD_BYTES;
    let mut source = Vec::with_capacity(frame_bytes);
    source.extend_from_slice(&1_u64.to_le_bytes());
    source.extend_from_slice(&(count as u64).to_le_bytes());
    for score in scores {
        source.extend_from_slice(&score.to_le_bytes());
    }
    let mut output = vec![0xa5; frame_bytes];
    let mut workspace = vec![0; count * WORD_BYTES];
    let written =
        codex_utils_hia_native::cognitive_learned_order(&source, &mut output, &mut workspace)
            .map_err(|_| RecallErrorV1::NativeBoundary)?;
    if written as usize != frame_bytes {
        return Err(RecallErrorV1::NativeBoundary);
    }
    decode_order(&output, count)
}

fn decode_order(output: &[u8], count: usize) -> Result<Vec<usize>, RecallErrorV1> {
    if count > MAX_GENERATION_BOUND_CANDIDATES || output.len() != HEADER_BYTES + count * WORD_BYTES
    {
        return Err(RecallErrorV1::NativeBoundary);
    }
    let word = |offset: usize| {
        let mut bytes = [0_u8; WORD_BYTES];
        bytes.copy_from_slice(&output[offset..offset + WORD_BYTES]);
        u64::from_le_bytes(bytes)
    };
    if word(0) != 1 || word(WORD_BYTES) != count as u64 {
        return Err(RecallErrorV1::NativeBoundary);
    }
    let mut seen = [false; MAX_GENERATION_BOUND_CANDIDATES];
    let mut indices = Vec::with_capacity(count);
    for offset in (HEADER_BYTES..output.len()).step_by(WORD_BYTES) {
        let value = word(offset);
        if value >= count as u64 || seen[value as usize] {
            return Err(RecallErrorV1::NativeBoundary);
        }
        seen[value as usize] = true;
        indices.push(value as usize);
    }
    Ok(indices)
}

#[cfg(test)]
mod tests {
    use super::*;
    use pretty_assertions::assert_eq;

    fn reply(words: &[u64]) -> Vec<u8> {
        words.iter().flat_map(|word| word.to_le_bytes()).collect()
    }

    #[test]
    fn union_native_order_retains_full_signed_score_and_stable_index_contract() {
        let scores = [i64::MIN, i64::MAX, -1, 0, i64::MAX, i64::MIN, 0];
        assert_eq!(
            order_scores(scores.into_iter()),
            Ok(vec![1, 4, 3, 6, 2, 0, 5])
        );
        assert_eq!(order_scores([].into_iter()), Ok(Vec::new()));
        for score in [i64::MIN, -1, 0, 1_i64 << 32, i64::MAX] {
            assert_eq!(
                order_scores(vec![score; MAX_GENERATION_BOUND_CANDIDATES].into_iter()),
                Ok((0..MAX_GENERATION_BOUND_CANDIDATES).collect())
            );
        }
        assert_eq!(
            order_scores(vec![0; MAX_GENERATION_BOUND_CANDIDATES + 1].into_iter()),
            Err(RecallErrorV1::NativeBoundary)
        );
    }

    #[test]
    fn union_native_reply_requires_exact_frame_and_complete_permutation() {
        let valid = reply(&[1, 3, 2, 0, 1]);
        assert_eq!(decode_order(&valid, 3), Ok(vec![2, 0, 1]));
        assert_eq!(decode_order(&reply(&[1, 0]), 0), Ok(Vec::new()));
        for length in 0..valid.len() {
            assert_eq!(
                decode_order(&valid[..length], 3),
                Err(RecallErrorV1::NativeBoundary)
            );
        }
        let mut extra = valid.clone();
        extra.push(0);
        assert_eq!(decode_order(&extra, 3), Err(RecallErrorV1::NativeBoundary));
        for words in [
            [0, 3, 2, 0, 1],
            [2, 3, 2, 0, 1],
            [1, 2, 2, 0, 1],
            [1, u64::MAX, 2, 0, 1],
            [1, 3, 2, 2, 1],
            [1, 3, 0, 0, 0],
            [1, 3, 3, 0, 1],
            [1, 3, u64::MAX, 0, 1],
        ] {
            assert_eq!(
                decode_order(&reply(&words), 3),
                Err(RecallErrorV1::NativeBoundary)
            );
        }
        assert_eq!(
            decode_order(&valid, MAX_GENERATION_BOUND_CANDIDATES + 1),
            Err(RecallErrorV1::NativeBoundary)
        );
    }
}
