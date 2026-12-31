//! Bounded support maxima for the already validated candidate cut.
//!
//! Identities and immutable payload stay typed. The existing aggregation
//! kernel receives only local slot indices and complete signed Q32 bits.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use super::CandidateUnionV1;
use super::EngramRecallReceiptV1;
use super::EngramSupportV1;
use super::FixedQ32;
use super::MAX_ACTIVE_NODES;
use super::MAX_GENERATION_BOUND_CANDIDATES;
use super::RecallErrorV1;
use super::support_for_entry;

const SLOTS_PER_FRAME: usize = 64;
const MAX_UPDATES_PER_FRAME: usize = 32_768;

#[cfg(feature = "hia-native")]
pub(super) fn collect(
    union: &CandidateUnionV1,
    engram: &EngramRecallReceiptV1,
) -> Result<BTreeMap<EngramSupportV1, FixedQ32>, RecallErrorV1> {
    collect_with(union, engram, |source, output, workspace| {
        codex_utils_hia_native::ndu_aggregation(source, output, workspace)
            .map_err(|_| RecallErrorV1::NativeBoundary)
    })
}

pub(super) fn collect_with(
    union: &CandidateUnionV1,
    engram: &EngramRecallReceiptV1,
    mut invoke: impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, RecallErrorV1>,
) -> Result<BTreeMap<EngramSupportV1, FixedQ32>, RecallErrorV1> {
    // Public callers already validated the union and receipt in their original
    // order. These checks bound the transport, not the public domain errors.
    if union.entries.len() > MAX_GENERATION_BOUND_CANDIDATES
        || engram.active_nodes.len() > MAX_ACTIVE_NODES
        || engram.active_nodes.iter().any(|node| {
            node.support.len() > MAX_GENERATION_BOUND_CANDIDATES
                || node.activation <= FixedQ32::ZERO
                || node.activation > FixedQ32::ONE
        })
    {
        return Err(RecallErrorV1::Arithmetic);
    }
    let identities = union
        .entries
        .iter()
        .map(support_for_entry)
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    let mut values = BTreeMap::new();
    for keys in identities.chunks(SLOTS_PER_FRAME) {
        let mut updates = Vec::new();
        let mut touched = vec![false; keys.len()];
        for node in &engram.active_nodes {
            if node.support.len() < keys.len() {
                for support in &node.support {
                    if let Ok(slot) = keys.binary_search(support) {
                        updates.push((slot, node.activation.raw()));
                        touched[slot] = true;
                    }
                }
            } else {
                for (slot, support) in keys.iter().enumerate() {
                    if node.support.binary_search(support).is_ok() {
                        updates.push((slot, node.activation.raw()));
                        touched[slot] = true;
                    }
                }
            }
        }
        // Each validated node has at most one update for each candidate.
        // 64 * 448 = 28,672, below the unchanged 32,768-update ABI bound.
        if updates.len() > MAX_UPDATES_PER_FRAME {
            return Err(RecallErrorV1::Arithmetic);
        }
        let slots = u64::try_from(keys.len()).map_err(|_| RecallErrorV1::Arithmetic)?;
        let update_count = u64::try_from(updates.len()).map_err(|_| RecallErrorV1::Arithmetic)?;
        let mut source = Vec::with_capacity(32 + 24 * keys.len() + 16 * updates.len());
        for word in [1, slots, update_count, 0] {
            source.extend_from_slice(&word.to_le_bytes());
        }
        for _ in keys {
            // Signed Maximum, present, initial zero: preserve max(0, ...).
            for word in [2_u64, 1, 0] {
                source.extend_from_slice(&word.to_le_bytes());
            }
        }
        for (slot, value) in updates {
            let slot = u64::try_from(slot).map_err(|_| RecallErrorV1::Arithmetic)?;
            source.extend_from_slice(&slot.to_le_bytes());
            source.extend_from_slice(&value.to_le_bytes());
        }
        let mut output = vec![0xa5; 48 + 16 * keys.len()];
        let mut workspace = vec![0; 16 * keys.len()];
        let written = invoke(&source, &mut output, &mut workspace)?;
        if usize::try_from(written).map_err(|_| RecallErrorV1::NativeBoundary)? != output.len() {
            return Err(RecallErrorV1::NativeBoundary);
        }
        for (index, expected) in [1, slots, 0, update_count, u64::MAX, 0]
            .into_iter()
            .enumerate()
        {
            if word(&output, index)? != expected {
                return Err(RecallErrorV1::NativeBoundary);
            }
        }
        for (slot, key) in keys.iter().enumerate() {
            let present = word(&output, 6 + 2 * slot)?;
            let raw = word(&output, 7 + 2 * slot)? as i64;
            if present != 1 || raw < 0 || raw > FixedQ32::ONE.raw() || touched[slot] != (raw > 0) {
                return Err(RecallErrorV1::NativeBoundary);
            }
            values.insert(key.clone(), FixedQ32::from_raw(raw));
        }
    }
    // The map stays local until every reply, including the last block, passes.
    values.retain(|_, activation| *activation > FixedQ32::ZERO);
    Ok(values)
}

fn word(bytes: &[u8], index: usize) -> Result<u64, RecallErrorV1> {
    let start = index.checked_mul(8).ok_or(RecallErrorV1::NativeBoundary)?;
    let end = start.checked_add(8).ok_or(RecallErrorV1::NativeBoundary)?;
    let value = bytes.get(start..end).ok_or(RecallErrorV1::NativeBoundary)?;
    Ok(u64::from_le_bytes(
        value
            .try_into()
            .map_err(|_| RecallErrorV1::NativeBoundary)?,
    ))
}
