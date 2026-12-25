//! Pure rank fusion over identities from the existing SQLite read transaction.
//!
//! The host only assigns order-preserving key indices and decodes the borrowed
//! ABI. HIA owns channel deduplication, ranks, integer scores and final ordering.
//! Queries, access checks, source revalidation and all writes stay with their owners.

use codex_utils_hia_native::NativeAbiError;

use super::AggregatedRank;
use super::CognitiveStoreError;
use super::MAX_RETRIEVAL_CHANNEL_CANDIDATES;
use super::MAX_RETRIEVAL_OWNER_CHANNELS;
use super::MemoryKey;
use super::RRF_K;
use super::RRF_SCALE;
use super::RetrievalChannel;
use super::RetrievalLimitObservation;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

const CHANNELS: [RetrievalChannel; MAX_RETRIEVAL_OWNER_CHANNELS] = [
    RetrievalChannel::MemoryFts,
    RetrievalChannel::EntityFts,
    RetrievalChannel::GraphOneHop,
    RetrievalChannel::Recency,
    RetrievalChannel::Causal,
    RetrievalChannel::Procedural,
    RetrievalChannel::ContradictionSupport,
];
const HEADER_BYTES: usize = 72;
const ROW_BYTES: usize = 80;
const REPLY_HEADER_BYTES: usize = 16;
type ChannelInput<'a> = (RetrievalChannel, &'a [MemoryKey], RetrievalLimitObservation);

fn boundary(message: impl Into<String>) -> CognitiveStoreError {
    CognitiveStoreError::NativeBoundary(message.into())
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

pub(super) fn rank(
    channels: &[ChannelInput<'_>; MAX_RETRIEVAL_OWNER_CHANNELS],
) -> Result<Vec<(MemoryKey, AggregatedRank)>, CognitiveStoreError> {
    rank_with(channels, codex_utils_hia_native::cognitive_retrieval_rank)
}

fn rank_with(
    channels: &[ChannelInput<'_>; MAX_RETRIEVAL_OWNER_CHANNELS],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Vec<(MemoryKey, AggregatedRank)>, CognitiveStoreError> {
    // FTS and recency use SQL LIMIT 32; graph/typed relation producers stop
    // at 32 values. Reject producer drift before crossing the borrowed ABI.
    for ((channel, keys, _), expected) in channels.iter().zip(CHANNELS) {
        if *channel != expected || keys.len() > MAX_RETRIEVAL_CHANNEL_CANDIDATES {
            return Err(boundary("native retrieval channel order or extent differs"));
        }
    }
    // MemoryKey's original Ord covers both the string identity and revision.
    // Index order is exactly that order; no candidate filtering happens here.
    let keys = channels
        .iter()
        .flat_map(|(_, keys, _)| keys.iter().cloned())
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    let indices = keys
        .iter()
        .enumerate()
        .map(|(index, key)| (key.clone(), index as u64))
        .collect::<BTreeMap<_, _>>();
    let mut source = Vec::with_capacity(
        HEADER_BYTES
            + channels
                .iter()
                .map(|(_, keys, _)| keys.len() * 8)
                .sum::<usize>(),
    );
    source.extend_from_slice(&1_u64.to_le_bytes());
    source.extend_from_slice(&(keys.len() as u64).to_le_bytes());
    for (_, values, _) in channels {
        source.extend_from_slice(&(values.len() as u64).to_le_bytes());
    }
    for (_, values, _) in channels {
        for key in *values {
            let index = indices
                .get(key)
                .ok_or_else(|| boundary("native retrieval identity mapping differs"))?;
            source.extend_from_slice(&index.to_le_bytes());
        }
    }
    let mut output = vec![0; REPLY_HEADER_BYTES + keys.len() * ROW_BYTES];
    let mut workspace = vec![0; keys.len() * ROW_BYTES];
    let written = invoke(&source, &mut output, &mut workspace)
        .map_err(|error| boundary(format!("native retrieval ranking failed: {error}")))?;
    if written as usize != output.len()
        || word(&output, /*offset*/ 0) != 1
        || word(&output, /*offset*/ 8) != keys.len() as u64
    {
        return Err(boundary("native retrieval reply envelope differs"));
    }
    let mut seen = vec![false; keys.len()];
    let mut ranked = Vec::with_capacity(keys.len());
    let mut previous = None;
    for row in output[REPLY_HEADER_BYTES..].chunks_exact(ROW_BYTES) {
        let index = usize::try_from(word(row, /*offset*/ 0))
            .map_err(|_| boundary("native retrieval key index exceeds usize"))?;
        if index >= keys.len() || seen[index] {
            return Err(boundary("native retrieval key permutation differs"));
        }
        seen[index] = true;
        let score = word(row, /*offset*/ 8);
        let mask = word(row, /*offset*/ 16);
        let maximum_score = MAX_RETRIEVAL_OWNER_CHANNELS as u64 * (RRF_SCALE / (RRF_K + 1));
        if score == 0 || score > maximum_score || mask == 0 || mask > 127 {
            return Err(boundary("native retrieval score or channels exceed bounds"));
        }
        if previous.is_some_and(|(previous_score, previous_index)| {
            score > previous_score || (score == previous_score && index <= previous_index)
        }) {
            return Err(boundary("native retrieval ordering differs"));
        }
        previous = Some((score, index));
        let mut aggregate = AggregatedRank {
            score,
            ..AggregatedRank::default()
        };
        for (channel_index, channel) in CHANNELS.iter().enumerate() {
            let rank = word(row, 24 + channel_index * 8);
            let present = mask & (1 << channel_index) != 0;
            if rank > MAX_RETRIEVAL_CHANNEL_CANDIDATES as u64 || (rank != 0) != present {
                return Err(boundary("native retrieval rank and channel mask differ"));
            }
            if present {
                aggregate.channels.insert(*channel);
                aggregate.ranks.insert(*channel, rank as u32);
            }
        }
        let rank_score: u64 = aggregate
            .ranks
            .values()
            .map(|rank| RRF_SCALE / (RRF_K + u64::from(*rank)))
            .sum();
        if score != rank_score {
            return Err(boundary("native retrieval score and ranks disagree"));
        }
        ranked.push((keys[index].clone(), aggregate));
    }
    Ok(ranked)
}

#[cfg(test)]
#[path = "cognitive_retrieval_rank_native_tests.rs"]
mod tests;
