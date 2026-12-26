//! Inclusion over the already validated, ordered Q32 candidate union.
//!
//! This bridge encodes scalars and decodes ordinal masks. It creates no source
//! scores, identities or ordering and cannot recover a failed native call by
//! evaluating the predicates in Rust.

use codex_utils_hia_native::NativeAbiError;

use crate::CandidateUnionEntryV1;
use crate::MAX_GENERATION_BOUND_CANDIDATES;
use crate::RecallErrorV1;
use crate::RetrievalPolicyV1;
use crate::generation_bound::AdmittedEntries;

const HEADER_BYTES: usize = 32;
const INPUT_ROW_BYTES: usize = 16;
const OUTPUT_ROW_BYTES: usize = 8;

pub(crate) fn admit<'a>(
    entries: &'a [CandidateUnionEntryV1],
    policy: &RetrievalPolicyV1,
) -> Result<AdmittedEntries<'a>, RecallErrorV1> {
    if entries.len() > MAX_GENERATION_BOUND_CANDIDATES {
        return Err(RecallErrorV1::CandidateLimitExceeded);
    }
    let rows = entries
        .iter()
        .map(|entry| (entry.weighted_score.raw(), entry.maximum_ood.raw()))
        .collect::<Vec<_>>();
    let masks = masks_with(
        &rows,
        policy.minimum_total_score.raw(),
        policy.maximum_ood.raw(),
        codex_utils_hia_native::memory_candidate_admission,
    )?;
    let mut score_admitted = Vec::new();
    let mut admitted = Vec::new();
    for (entry, mask) in entries.iter().zip(masks) {
        if mask != 0 {
            score_admitted.push(entry);
        }
        if mask == 3 {
            admitted.push(entry);
        }
    }
    Ok((score_admitted, admitted))
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

fn masks_with(
    rows: &[(i64, u64)],
    minimum_score: i64,
    maximum_ood: u64,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Vec<u64>, RecallErrorV1> {
    if rows.len() > MAX_GENERATION_BOUND_CANDIDATES {
        return Err(RecallErrorV1::CandidateLimitExceeded);
    }
    let mut source = Vec::with_capacity(HEADER_BYTES + rows.len() * INPUT_ROW_BYTES);
    source.extend_from_slice(&1_u64.to_le_bytes());
    source.extend_from_slice(&(rows.len() as u64).to_le_bytes());
    source.extend_from_slice(&minimum_score.to_le_bytes());
    source.extend_from_slice(&maximum_ood.to_le_bytes());
    for (score, ood) in rows {
        source.extend_from_slice(&score.to_le_bytes());
        source.extend_from_slice(&ood.to_le_bytes());
    }
    let mut output = vec![0; HEADER_BYTES + rows.len() * OUTPUT_ROW_BYTES];
    let written =
        invoke(&source, &mut output, &mut []).map_err(|_| RecallErrorV1::NativeBoundary)?;
    if written as usize != output.len()
        || word(&output, 0) != 1
        || word(&output, 8) != rows.len() as u64
    {
        return Err(RecallErrorV1::NativeBoundary);
    }
    let score_count = word(&output, 16);
    let risk_count = word(&output, 24);
    if score_count > rows.len() as u64 || risk_count > score_count {
        return Err(RecallErrorV1::NativeBoundary);
    }
    let mut masks = Vec::with_capacity(rows.len());
    let mut actual_score_count = 0_u64;
    let mut actual_risk_count = 0_u64;
    for row in output[HEADER_BYTES..].chunks_exact(OUTPUT_ROW_BYTES) {
        let mask = word(row, 0);
        match mask {
            0 => {}
            1 => actual_score_count += 1,
            3 => {
                actual_score_count += 1;
                actual_risk_count += 1;
            }
            _ => return Err(RecallErrorV1::NativeBoundary),
        }
        masks.push(mask);
    }
    if actual_score_count != score_count || actual_risk_count != risk_count {
        return Err(RecallErrorV1::NativeBoundary);
    }
    Ok(masks)
}

#[cfg(test)]
#[path = "candidate_admission_native_tests.rs"]
mod tests;
