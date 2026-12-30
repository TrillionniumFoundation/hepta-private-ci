//! Frozen pre-polarity Recall V1 archive values.
//!
//! These retain the original group-digest fields and V1 logical identities.
//! They are deliberately distinct from the current generated Recall type:
//! decoding historical bytes never invents a polarity, upgrades a digest, or
//! grants current recall or write authority. Current producers use codec V2.

use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use crate::EngramRecallReceiptV1;
use crate::GeneratorErrorV1;
use crate::RecallAbstentionReasonV1;
use crate::RecallDispositionV1;
use crate::RecallErrorV1;
use crate::RetrievalChannelV1;
use crate::RetrievalGeneratorReceiptV1;

#[path = "checkpoint_legacy_engram.rs"]
mod engram;

const MAX_GENERATION_BOUND_CANDIDATES: usize = 512;
const MAX_GENERATION_BOUND_RESULTS: usize = 16;
const MAX_RETRIEVAL_GENERATORS: usize = 8;
const RETRIEVAL_CHANNEL_COUNT: u32 = 8;
const RECALL_PACKET_DOMAIN: &[u8] = b"hepta.recall-packet.v1";
const SOURCE_COMPLETENESS_DOMAIN: &[u8] = b"hepta.retrieval-source-completeness.v1";
const GENERATED_RECALL_DOMAIN: &[u8] = b"hepta.generated-recall.v1";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecallSelectionV1 {
    pub record_id: StableId,
    pub record_revision: Revision,
    pub record_digest: Digest32,
    pub weighted_score: FixedQ32,
    pub maximum_ood: ProbabilityQ32,
    pub channels: Vec<RetrievalChannelV1>,
    pub support_digests: Vec<Digest32>,
    pub contradiction_group_digests: Vec<Digest32>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecallPacketV1 {
    pub cue_digest: Digest32,
    pub policy_digest: Digest32,
    pub candidate_union_digest: Digest32,
    pub generation_vector_digest: Digest32,
    pub disposition: RecallDispositionV1,
    pub selections: Vec<RecallSelectionV1>,
    pub omitted_count: u32,
    pub distinct_channels: u32,
    pub engram: Option<EngramRecallReceiptV1>,
    pub packet_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl RecallPacketV1 {
    pub fn validate(&self) -> Result<(), RecallErrorV1> {
        for (name, digest) in [
            ("cue", self.cue_digest),
            ("policy", self.policy_digest),
            ("candidate_union", self.candidate_union_digest),
            ("generation_vector", self.generation_vector_digest),
            ("recall_packet", self.packet_digest),
        ] {
            ensure_digest(name, digest)?;
        }
        match self.disposition {
            RecallDispositionV1::Recalled if self.selections.is_empty() => {
                return Err(RecallErrorV1::InvalidRecallDisposition);
            }
            RecallDispositionV1::Abstained(_) if !self.selections.is_empty() => {
                return Err(RecallErrorV1::InvalidRecallDisposition);
            }
            RecallDispositionV1::Abstained(_) if self.omitted_count != 0 => {
                return Err(RecallErrorV1::InvalidRecallDisposition);
            }
            RecallDispositionV1::Recalled if self.distinct_channels == 0 => {
                return Err(RecallErrorV1::InvalidRecallDisposition);
            }
            _ => {}
        }
        if self.selections.len() > MAX_GENERATION_BOUND_RESULTS {
            return Err(RecallErrorV1::InvalidMaximumResults);
        }
        let candidate_count = self
            .selections
            .len()
            .checked_add(usize::try_from(self.omitted_count).unwrap_or(usize::MAX))
            .ok_or(RecallErrorV1::CandidateLimitExceeded)?;
        if candidate_count > MAX_GENERATION_BOUND_CANDIDATES {
            return Err(RecallErrorV1::CandidateLimitExceeded);
        }
        if self.distinct_channels > RETRIEVAL_CHANNEL_COUNT {
            return Err(RecallErrorV1::InvalidRecallChannelCount);
        }
        if let Some(engram) = &self.engram
            && self.disposition == RecallDispositionV1::Recalled
            && usize::try_from(engram.resources.candidate_records).unwrap_or(usize::MAX)
                != candidate_count
        {
            return Err(RecallErrorV1::InvalidEngram(
                "engram candidate count differs from recall packet".to_string(),
            ));
        }
        if self.authority.grants_any() {
            return Err(RecallErrorV1::AuthorityGranted);
        }
        if let Some(engram) = &self.engram {
            engram::validate_legacy_receipt(engram)
                .map_err(|error| RecallErrorV1::InvalidEngram(error.to_string()))?;
            if engram.generation_vector_digest != self.generation_vector_digest {
                return Err(RecallErrorV1::InvalidEngram(
                    "engram generation differs from recall packet".to_string(),
                ));
            }
        }
        let mut identities = BTreeSet::new();
        let mut previous: Option<&RecallSelectionV1> = None;
        for selection in &self.selections {
            ensure_digest("selection_record", selection.record_digest)?;
            if selection.weighted_score < FixedQ32::ZERO || selection.weighted_score > FixedQ32::ONE
            {
                return Err(RecallErrorV1::ScoreOutOfRange("selection_weighted_score"));
            }
            if selection.channels.is_empty() || selection.support_digests.is_empty() {
                return Err(RecallErrorV1::InvalidRecallSelection(
                    selection.record_id.to_string(),
                ));
            }
            if !is_strictly_sorted_unique(&selection.channels)
                || !is_strictly_sorted_unique(&selection.support_digests)
                || selection
                    .support_digests
                    .iter()
                    .any(|digest| digest.is_zero())
                || !is_strictly_sorted_unique(&selection.contradiction_group_digests)
                || selection
                    .contradiction_group_digests
                    .iter()
                    .any(|digest| digest.is_zero())
            {
                return Err(RecallErrorV1::NonCanonicalCollection("recall_selection"));
            }
            if !identities.insert((selection.record_id.clone(), selection.record_revision)) {
                return Err(RecallErrorV1::DuplicateRecallSelection(
                    selection.record_id.to_string(),
                ));
            }
            if let Some(left) = previous {
                let ordered = if let Some(engram) = &self.engram {
                    let left_activation = engram
                        .support_strength(&left.record_id, left.record_revision)
                        .ok_or_else(|| {
                            RecallErrorV1::InvalidEngram(
                                "selected record has no active engram support".to_string(),
                            )
                        })?;
                    let right_activation = engram
                        .support_strength(&selection.record_id, selection.record_revision)
                        .ok_or_else(|| {
                            RecallErrorV1::InvalidEngram(
                                "selected record has no active engram support".to_string(),
                            )
                        })?;
                    left_activation > right_activation
                        || (left_activation == right_activation
                            && (left.weighted_score > selection.weighted_score
                                || (left.weighted_score == selection.weighted_score
                                    && (left.record_id < selection.record_id
                                        || (left.record_id == selection.record_id
                                            && left.record_revision < selection.record_revision)))))
                } else {
                    left.weighted_score > selection.weighted_score
                        || (left.weighted_score == selection.weighted_score
                            && (left.record_id < selection.record_id
                                || (left.record_id == selection.record_id
                                    && left.record_revision < selection.record_revision)))
                };
                if !ordered {
                    return Err(RecallErrorV1::NonCanonicalCollection("recall_selections"));
                }
            } else if let Some(engram) = &self.engram
                && engram
                    .support_strength(&selection.record_id, selection.record_revision)
                    .is_none()
            {
                return Err(RecallErrorV1::InvalidEngram(
                    "selected record has no active engram support".to_string(),
                ));
            }
            previous = Some(selection);
        }
        let selected_channels = self
            .selections
            .iter()
            .flat_map(|selection| selection.channels.iter().copied())
            .collect::<BTreeSet<_>>();
        if u32::try_from(selected_channels.len()).unwrap_or(u32::MAX) > self.distinct_channels {
            return Err(RecallErrorV1::InvalidRecallChannelCount);
        }
        if self.packet_digest != self.compute_packet_digest() {
            return Err(RecallErrorV1::DigestMismatch("recall_packet"));
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_packet_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(RECALL_PACKET_DOMAIN);
        push_digest(&mut bytes, self.cue_digest);
        push_digest(&mut bytes, self.policy_digest);
        push_digest(&mut bytes, self.candidate_union_digest);
        push_digest(&mut bytes, self.generation_vector_digest);
        push_recall_disposition(&mut bytes, self.disposition);
        push_u64(&mut bytes, u64::from(self.omitted_count));
        push_u64(&mut bytes, u64::from(self.distinct_channels));
        match &self.engram {
            Some(engram) => {
                bytes.push(1);
                push_digest(&mut bytes, engram.receipt_digest);
            }
            None => bytes.push(0),
        }
        push_len(&mut bytes, self.selections.len());
        for selection in &self.selections {
            push_id(&mut bytes, &selection.record_id);
            push_u64(&mut bytes, selection.record_revision.get());
            push_digest(&mut bytes, selection.record_digest);
            push_i64(&mut bytes, selection.weighted_score.raw());
            push_u64(&mut bytes, selection.maximum_ood.raw());
            push_len(&mut bytes, selection.channels.len());
            for channel in &selection.channels {
                bytes.push(channel_code(*channel));
            }
            push_len(&mut bytes, selection.support_digests.len());
            for digest in &selection.support_digests {
                push_digest(&mut bytes, *digest);
            }
            push_len(&mut bytes, selection.contradiction_group_digests.len());
            for digest in &selection.contradiction_group_digests {
                push_digest(&mut bytes, *digest);
            }
        }
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GeneratedRecallV1 {
    pub packet: RecallPacketV1,
    pub generator_receipts: Vec<RetrievalGeneratorReceiptV1>,
    pub source_completeness_digest: Digest32,
    pub receipt_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl GeneratedRecallV1 {
    pub fn validate(&self) -> Result<(), GeneratorErrorV1> {
        self.packet.validate().map_err(GeneratorErrorV1::Recall)?;
        validate_receipts(&self.generator_receipts, self.source_completeness_digest)?;
        if self
            .generator_receipts
            .iter()
            .any(|receipt| receipt.generation_vector_digest != self.packet.generation_vector_digest)
        {
            return Err(GeneratorErrorV1::GenerationVectorMismatch);
        }
        if self.authority.grants_any() {
            return Err(GeneratorErrorV1::AuthorityGranted);
        }
        if self.receipt_digest != self.compute_receipt_digest() {
            return Err(GeneratorErrorV1::DigestMismatch("generated_recall"));
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_receipt_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(GENERATED_RECALL_DOMAIN);
        push_digest(&mut bytes, self.packet.packet_digest);
        push_digest(&mut bytes, self.source_completeness_digest);
        push_len(&mut bytes, self.generator_receipts.len());
        for receipt in &self.generator_receipts {
            push_digest(&mut bytes, receipt.receipt_digest);
        }
        Digest32::of_bytes(&bytes)
    }
}

fn validate_receipts(
    receipts: &[RetrievalGeneratorReceiptV1],
    expected_completeness_digest: Digest32,
) -> Result<(), GeneratorErrorV1> {
    if receipts.is_empty() || receipts.len() > MAX_RETRIEVAL_GENERATORS {
        return Err(GeneratorErrorV1::InvalidGeneratorCount);
    }
    let mut seen = BTreeSet::new();
    let mut previous = None;
    for receipt in receipts {
        receipt.validate()?;
        if !seen.insert(receipt.generator) {
            return Err(GeneratorErrorV1::DuplicateGenerator(receipt.generator));
        }
        if previous.is_some_and(|value| value >= receipt.generator) {
            return Err(GeneratorErrorV1::NonCanonicalGeneratorOrder);
        }
        previous = Some(receipt.generator);
    }
    let mut bytes = Vec::new();
    bytes.extend_from_slice(SOURCE_COMPLETENESS_DOMAIN);
    push_len(&mut bytes, receipts.len());
    for receipt in receipts {
        push_digest(&mut bytes, receipt.receipt_digest);
    }
    if Digest32::of_bytes(&bytes) != expected_completeness_digest {
        return Err(GeneratorErrorV1::DigestMismatch("source_completeness"));
    }
    Ok(())
}

fn ensure_digest(name: &'static str, digest: Digest32) -> Result<(), RecallErrorV1> {
    if digest.is_zero() {
        return Err(RecallErrorV1::EmptyDigest(name));
    }
    Ok(())
}

fn is_strictly_sorted_unique<T: Ord>(values: &[T]) -> bool {
    values.windows(2).all(|pair| pair[0] < pair[1])
}

fn push_recall_disposition(bytes: &mut Vec<u8>, value: RecallDispositionV1) {
    match value {
        RecallDispositionV1::Recalled => bytes.push(0),
        RecallDispositionV1::Abstained(reason) => {
            bytes.push(1);
            bytes.push(abstention_reason_code(reason));
        }
    }
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    push_len(bytes, raw.len());
    bytes.extend_from_slice(raw);
}

fn push_digest(bytes: &mut Vec<u8>, value: Digest32) {
    bytes.extend_from_slice(value.as_array());
}

fn push_len(bytes: &mut Vec<u8>, value: usize) {
    push_u64(bytes, u64::try_from(value).unwrap_or(u64::MAX));
}

fn push_u64(bytes: &mut Vec<u8>, value: u64) {
    bytes.extend_from_slice(&value.to_be_bytes());
}

fn push_i64(bytes: &mut Vec<u8>, value: i64) {
    bytes.extend_from_slice(&value.to_be_bytes());
}

const fn channel_code(value: RetrievalChannelV1) -> u8 {
    match value {
        RetrievalChannelV1::Lexical => 0,
        RetrievalChannelV1::Vector => 1,
        RetrievalChannelV1::Entity => 2,
        RetrievalChannelV1::Temporal => 3,
        RetrievalChannelV1::Causal => 4,
        RetrievalChannelV1::Procedural => 5,
        RetrievalChannelV1::ContradictionSupport => 6,
        RetrievalChannelV1::Graph => 7,
    }
}

const fn abstention_reason_code(value: RecallAbstentionReasonV1) -> u8 {
    match value {
        RecallAbstentionReasonV1::NoCandidate => 0,
        RecallAbstentionReasonV1::InsufficientChannelCoverage => 1,
        RecallAbstentionReasonV1::ScoreBelowFloor => 2,
        RecallAbstentionReasonV1::OutOfDistribution => 3,
        RecallAbstentionReasonV1::ContradictoryEvidence => 4,
    }
}
