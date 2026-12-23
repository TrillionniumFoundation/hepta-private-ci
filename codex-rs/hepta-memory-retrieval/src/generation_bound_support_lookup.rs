//! One-record maximum after the packet's original receipt validation.
//!
//! A vacant SignedMaximum slot preserves None independently of Some(0).
//! Only matched activation bits enter the existing NDU aggregation ABI;
//! complete record identities remain typed and are compared without encoding.

use super::EngramRecallReceiptV1;
use super::FixedQ32;
use super::RecallErrorV1;
use super::Revision;
use super::StableId;

pub(super) fn maximum(
    engram: &EngramRecallReceiptV1,
    record_id: &StableId,
    record_revision: Revision,
) -> Result<Option<FixedQ32>, RecallErrorV1> {
    #[cfg(feature = "hia-native")]
    {
        maximum_with(
            engram,
            record_id,
            record_revision,
            |source, output, workspace| {
                codex_utils_hia_native::ndu_aggregation(source, output, workspace)
                    .map_err(|_| RecallErrorV1::NativeBoundary)
            },
        )
    }
    #[cfg(not(feature = "hia-native"))]
    {
        Ok(engram.support_strength(record_id, record_revision))
    }
}

#[cfg(any(feature = "hia-native", test))]
pub(super) fn maximum_with(
    engram: &EngramRecallReceiptV1,
    record_id: &StableId,
    record_revision: Revision,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, RecallErrorV1>,
) -> Result<Option<FixedQ32>, RecallErrorV1> {
    // The public receipt validator has already enforced these bounds and the
    // canonical support order. Keep this transport check after that validator.
    if engram.active_nodes.len() > crate::MAX_ACTIVE_NODES
        || engram
            .active_nodes
            .iter()
            .any(|node| node.support.len() > super::MAX_GENERATION_BOUND_CANDIDATES)
    {
        return Err(RecallErrorV1::Arithmetic);
    }
    let updates = engram
        .active_nodes
        .iter()
        .filter(|node| {
            node.support
                .binary_search_by(|support| {
                    support
                        .record_id
                        .cmp(record_id)
                        .then_with(|| support.record_revision.cmp(&record_revision))
                })
                .is_ok()
        })
        .map(|node| node.activation.raw())
        .collect::<Vec<_>>();
    let update_count = u64::try_from(updates.len()).map_err(|_| RecallErrorV1::Arithmetic)?;
    // One slot and at most 448 updates: 7,224 input bytes, 64 output bytes,
    // and 16 workspace bytes. No activation arithmetic or Q32 rounding.
    let mut source = Vec::with_capacity(56 + 16 * updates.len());
    for word in [1, 1, update_count, 0, 2, 0, 0] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for raw in &updates {
        source.extend_from_slice(&0_u64.to_le_bytes());
        source.extend_from_slice(&raw.to_le_bytes());
    }
    let mut output = [0xa5; 64];
    let mut workspace = [0; 16];
    let written = invoke(&source, &mut output, &mut workspace)?;
    if written != 64 {
        return Err(RecallErrorV1::NativeBoundary);
    }
    for (index, expected) in [1, 1, 0, update_count, u64::MAX, 0].into_iter().enumerate() {
        if word(&output, index)? != expected {
            return Err(RecallErrorV1::NativeBoundary);
        }
    }
    let present = word(&output, /*index*/ 6)?;
    let raw = word(&output, /*index*/ 7)? as i64;
    if updates.is_empty() {
        if present != 0 || raw != 0 {
            return Err(RecallErrorV1::NativeBoundary);
        }
        return Ok(None);
    }
    // Admit only a present input value. The selected maximum is computed by
    // the locked kernel; this is a membership check, not a Rust maximum fold.
    if present != 1 || !updates.contains(&raw) {
        return Err(RecallErrorV1::NativeBoundary);
    }
    Ok(Some(FixedQ32::from_raw(raw)))
}

#[cfg(any(feature = "hia-native", test))]
fn word(bytes: &[u8], index: usize) -> Result<u64, RecallErrorV1> {
    let start = index.checked_mul(8).ok_or(RecallErrorV1::NativeBoundary)?;
    let end = start.checked_add(8).ok_or(RecallErrorV1::NativeBoundary)?;
    Ok(u64::from_le_bytes(
        bytes
            .get(start..end)
            .ok_or(RecallErrorV1::NativeBoundary)?
            .try_into()
            .map_err(|_| RecallErrorV1::NativeBoundary)?,
    ))
}
