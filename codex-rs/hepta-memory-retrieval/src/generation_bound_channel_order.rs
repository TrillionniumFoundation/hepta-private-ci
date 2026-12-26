//! Channel/rank/full-identity ordering through the existing learned-order ABI.
//!
//! The original whole-cut validation already built `records` in complete
//! StableId/Revision order. Only its dense rank is encoded; candidate payloads
//! remain owned by the caller and are moved only after complete acceptance.

use std::collections::BTreeMap;

use super::Digest32;
use super::MAX_GENERATION_BOUND_CANDIDATES;
use super::RecallErrorV1;
use super::RetrievalChannelCandidateV1;
use super::Revision;
use super::StableId;

#[cfg(feature = "hia-native")]
pub(super) fn order(
    candidates: &mut [RetrievalChannelCandidateV1],
    records: &BTreeMap<(StableId, Revision), Digest32>,
) -> Result<(), RecallErrorV1> {
    order_with(candidates, records, |rows| {
        super::order_admitted_scores(rows, |row| row.0)
    })
}

pub(super) fn order_with(
    candidates: &mut [RetrievalChannelCandidateV1],
    records: &BTreeMap<(StableId, Revision), Digest32>,
    order: impl FnOnce(&mut [(i64, usize)]) -> Result<(), RecallErrorV1>,
) -> Result<(), RecallErrorV1> {
    if candidates.len() > MAX_GENERATION_BOUND_CANDIDATES || records.len() > candidates.len() {
        return Err(RecallErrorV1::Arithmetic);
    }
    let identities = records
        .keys()
        .enumerate()
        .map(|(rank, (id, revision))| ((id, *revision), rank))
        .collect::<BTreeMap<_, _>>();
    let mut rows = Vec::with_capacity(candidates.len());
    for (index, candidate) in candidates.iter().enumerate() {
        if candidate.channel_rank == 0 {
            return Err(RecallErrorV1::Arithmetic);
        }
        let rank = *identities
            .get(&(&candidate.record.record_id, candidate.record.revision))
            .ok_or(RecallErrorV1::Arithmetic)?;
        let rank = u64::try_from(rank).map_err(|_| RecallErrorV1::Arithmetic)?;
        let channel = u64::from(super::channel_code(candidate.channel));
        // Each lower field fits wholly below the next field. The full key is
        // at most 2^44 - 1, so signed descending order is exact without loss.
        let key = 7_u64
            .checked_sub(channel)
            .and_then(|value| value.checked_mul(1_u64 << 32))
            .and_then(|value| value.checked_add(u64::from(u32::MAX - candidate.channel_rank)))
            .and_then(|value| value.checked_mul(/*rhs*/ 512))
            .and_then(|value| {
                511_u64
                    .checked_sub(rank)
                    .and_then(|rank| value.checked_add(rank))
            })
            .ok_or(RecallErrorV1::Arithmetic)?;
        rows.push((
            i64::try_from(key).map_err(|_| RecallErrorV1::Arithmetic)?,
            index,
        ));
    }
    let original = rows.clone();
    order(&mut rows)?;

    let mut seen = vec![false; candidates.len()];
    let mut destinations = vec![0; candidates.len()];
    let mut previous = None;
    for (destination, &(key, index)) in rows.iter().enumerate() {
        if index >= candidates.len() || seen[index] || original[index].0 != key {
            return Err(RecallErrorV1::Arithmetic);
        }
        if previous.is_some_and(|(previous_key, previous_index)| {
            key > previous_key || (key == previous_key && index <= previous_index)
        }) {
            return Err(RecallErrorV1::Arithmetic);
        }
        seen[index] = true;
        destinations[index] = destination;
        previous = Some((key, index));
    }
    for index in 0..candidates.len() {
        while destinations[index] != index {
            let destination = destinations[index];
            candidates.swap(index, destination);
            destinations.swap(index, destination);
        }
    }
    Ok(())
}
