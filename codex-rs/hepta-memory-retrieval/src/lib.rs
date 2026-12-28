//! Explainable, snapshot-revalidated local memory retrieval.

#![forbid(unsafe_code)]

mod checkpoint_codec;
mod decision;
mod engram;
mod fast_memory;
mod generation_bound;
mod generator;
mod lifecycle;
mod lifecycle_append;
mod memory_cell;
mod memory_cell_shadow;
mod meta_network;
mod v2;

pub use memory_cell::MemorySourceVerifierV1;
pub use memory_cell::revalidate_memory_readout_v1;
pub use memory_cell_shadow::MemoryCellRuntimeErrorV1;
pub use memory_cell_shadow::MemoryCellShadowTickV1;
pub use memory_cell_shadow::run_memory_cell_tick;

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

pub use checkpoint_codec::LegacyGeneratedRecallV1;
pub use checkpoint_codec::LegacyRecallPacketV1;
pub use checkpoint_codec::LegacyRecallSelectionV1;
pub use checkpoint_codec::MAX_ENGRAM_CHECKPOINT_BYTES_V1;
pub use checkpoint_codec::MAX_RECALL_CHECKPOINT_BYTES_V1;
pub use checkpoint_codec::MAX_RECALL_CHECKPOINT_BYTES_V2;
pub use checkpoint_codec::MemoryCheckpointCodecErrorV1;
pub use checkpoint_codec::decode_engram_checkpoint_v1;
pub use checkpoint_codec::decode_recall_checkpoint_v1;
pub use checkpoint_codec::decode_recall_checkpoint_v2;
pub use checkpoint_codec::encode_engram_checkpoint_v1;
pub use checkpoint_codec::encode_recall_checkpoint_v1;
pub use checkpoint_codec::encode_recall_checkpoint_v2;
pub use decision::AssignmentErrorV1;
pub use decision::RetrievalAssignmentCompletenessV1;
pub use decision::RetrievalAssignmentObservationV1;
pub use decision::RetrievalCandidateIdentityV1;
pub use decision::observe_retrieval_assignment;
pub use engram::ActiveEngramNodeV1;
pub use engram::EngramActivationPathV1;
pub use engram::EngramContradictionV1;
pub use engram::EngramDynamicsPolicyV1;
pub use engram::EngramErrorV1;
pub use engram::EngramNodeV1;
pub use engram::EngramPopulationV1;
pub use engram::EngramRecallReceiptV1;
pub use engram::EngramResourceReceiptV1;
pub use engram::EngramSnapshotV1;
pub use engram::EngramSupportV1;
pub use engram::MAX_ACTIVATION_PATHS;
pub use engram::MAX_ACTIVE_NODES;
pub use engram::MAX_ACTIVE_PER_POPULATION;
pub use engram::MAX_ENGRAM_GRAPH_HOPS;
pub use engram::MAX_ENGRAM_NODES;
pub use engram::MAX_ENGRAM_SETTLING_STEPS;
pub use engram::MAX_ENGRAM_SYNAPSES;
pub use engram::SynapseRelationV1;
pub use engram::SynapseV1;
pub use engram::recall_with_engram;
pub use engram::settle_engram;
pub use fast_memory::FastMemoryCandidateV1;
pub use fast_memory::FastMemoryConfigV1;
pub use fast_memory::FastMemoryErrorV1;
pub use fast_memory::FastMemoryPredictionV1;
pub use fast_memory::FastMemoryRecallV1;
pub use fast_memory::FastMemoryScoreV1;
pub use fast_memory::FastMemoryUpdateV1;
pub use fast_memory::FastMemoryV1;
pub use generation_bound::CandidateUnionEntryV1;
pub use generation_bound::CandidateUnionV1;
pub use generation_bound::CanonicalRecallSelectionBindingV1;
pub use generation_bound::CanonicalRecallShadowContextV1;
pub use generation_bound::ContradictionEvidenceV1;
pub use generation_bound::ContradictionPolarityV1;
pub use generation_bound::MAX_GENERATION_BOUND_CANDIDATES;
pub use generation_bound::MAX_GENERATION_BOUND_RESULTS;
pub use generation_bound::MemoryCueV1;
pub use generation_bound::RecallAbstentionReasonV1;
pub use generation_bound::RecallDispositionV1;
pub use generation_bound::RecallErrorV1;
pub use generation_bound::RecallPacketV1;
pub use generation_bound::RecallSelectionV1;
pub use generation_bound::RetrievalChannelCandidateV1;
pub use generation_bound::RetrievalChannelV1;
pub use generation_bound::RetrievalChannelWeightV1;
pub use generation_bound::RetrievalPolicyV1;
pub use generation_bound::adapt_generation_bound_recall_to_canonical_shadow_v1;
pub use generation_bound::build_candidate_union;
pub use generation_bound::recall;
pub use generator::GeneratedCandidateInputV1;
pub use generator::GeneratedCandidateUnionV1;
pub use generator::GeneratedRecallV1;
pub use generator::GeneratorErrorV1;
pub use generator::MAX_RETRIEVAL_GENERATORS;
pub use generator::RetrievalGeneratorBatchV1;
pub use generator::RetrievalGeneratorOwnerV1;
pub use generator::RetrievalGeneratorReceiptV1;
pub use generator::RetrievalSourceCompletenessV1;
pub use generator::build_candidate_union_from_generated;
pub use generator::compile_cue;
pub use generator::recall_generated;
pub use generator::recall_generated_with_engram;
pub use lifecycle::AcknowledgedRetrievalV1;
pub use lifecycle::ConsumedRetrievalV1;
pub use lifecycle::DurableDecisionPortV1;
pub use lifecycle::DurableDecisionRecordV1;
pub use lifecycle::LifecycleErrorV1;
pub use lifecycle::PublishedRetrievalV1;
pub use lifecycle::QualifiedDecisionV1;
pub use lifecycle::QuarantinedUnknownOutcomeV1;
pub use lifecycle::RetrievalExecutionIdentityPartsV1;
pub use lifecycle::RetrievalExecutionIdentityV1;
pub use lifecycle::RetrievalLifecyclePhaseV1;
pub use lifecycle::SealedSnapshotV1;
pub use lifecycle::TenantBoundExecutionV1;
pub use lifecycle::ValidatedRequestV1;
pub use lifecycle_append::DurableDecisionAppendErrorV1;
pub use lifecycle_append::DurableDecisionTransitionErrorV1;
pub use lifecycle_append::append_durable_decision_checked_v1;
pub use lifecycle_append::validate_durable_decision_append_v1;
pub use meta_network::MemoryMetaBatchErrorV1;
pub use meta_network::MemoryMetaCellTickSpecV1;
pub use meta_network::MemoryMetaEvidenceLookupV1;
pub use meta_network::MemoryMetaPreTickPlanV1;
pub use meta_network::MemoryMetaPreselectedShadowV1;
pub use meta_network::MemoryMetaRecordLookupV1;
pub use meta_network::MemoryMetaShadowBatchV1;
pub use meta_network::plan_memory_meta_pre_ticks_shadow_v1;
pub use meta_network::run_memory_meta_batch_shadow_v1;
pub use meta_network::run_memory_meta_preselected_evidence_checked_shadow_v1;
pub use meta_network::run_memory_meta_preselected_record_checked_shadow_v1;
pub use meta_network::run_memory_meta_preselected_shadow_v1;
pub use v2::RetrievalReceiptV2;
pub use v2::retrieve_v2;

const MAX_CANDIDATES: usize = 16_384;
const MAX_RESULTS: usize = 256;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalCandidate {
    pub record: MemoryRecord,
    pub snapshot_digest: Digest32,
    pub lexical_score: FixedQ32,
    pub graph_score: FixedQ32,
    pub freshness_score: FixedQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalRequest {
    pub query_id: StableId,
    pub query_digest: Digest32,
    pub snapshot_digest: Digest32,
    pub maximum_results: usize,
    pub candidates: Vec<RetrievalCandidate>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalResult {
    pub record_id: StableId,
    pub record_digest: Digest32,
    pub total_score: FixedQ32,
    pub lexical_score: FixedQ32,
    pub graph_score: FixedQ32,
    pub freshness_score: FixedQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalReceipt {
    pub query_id: StableId,
    pub snapshot_digest: Digest32,
    pub results: Vec<RetrievalResult>,
    pub omitted_count: usize,
    pub receipt_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    EmptyDigest(&'static str),
    InvalidMaximumResults,
    CandidateLimitExceeded,
    SnapshotMismatch(String),
    DuplicateRecord(String),
    InvalidRecord(String),
    TombstoneRecord(String),
    Arithmetic,
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for Error {}

pub fn retrieve(request: RetrievalRequest) -> Result<RetrievalReceipt, Error> {
    retrieve_request(&request)
}

fn retrieve_request(request: &RetrievalRequest) -> Result<RetrievalReceipt, Error> {
    if request.query_digest.is_zero() {
        return Err(Error::EmptyDigest("query"));
    }
    if request.snapshot_digest.is_zero() {
        return Err(Error::EmptyDigest("snapshot"));
    }
    if request.maximum_results == 0 || request.maximum_results > MAX_RESULTS {
        return Err(Error::InvalidMaximumResults);
    }
    if request.candidates.len() > MAX_CANDIDATES {
        return Err(Error::CandidateLimitExceeded);
    }

    let mut seen = BTreeSet::new();
    let mut results = Vec::with_capacity(request.candidates.len());
    for candidate in &request.candidates {
        if candidate.snapshot_digest != request.snapshot_digest {
            return Err(Error::SnapshotMismatch(
                candidate.record.record_id.to_string(),
            ));
        }
        candidate
            .record
            .validate()
            .map_err(|error| Error::InvalidRecord(error.to_string()))?;
        // Retrieval candidates must already be current, live records. Reject
        // the entire request rather than silently changing its candidate set
        // or counting deleted records as ordinary top-k omissions.
        if candidate.record.state == RecordState::Tombstone {
            return Err(Error::TombstoneRecord(
                candidate.record.record_id.to_string(),
            ));
        }
        if !seen.insert(candidate.record.record_id.clone()) {
            return Err(Error::DuplicateRecord(
                candidate.record.record_id.to_string(),
            ));
        }
        let score = candidate
            .lexical_score
            .checked_add(candidate.graph_score)
            .and_then(|value| value.checked_add(candidate.freshness_score))
            .map_err(|_| Error::Arithmetic)?;
        let record_digest = candidate.record.record_digest();
        results.push(RetrievalResult {
            record_id: candidate.record.record_id.clone(),
            record_digest,
            total_score: score,
            lexical_score: candidate.lexical_score,
            graph_score: candidate.graph_score,
            freshness_score: candidate.freshness_score,
        });
    }
    results.sort_by(|left, right| {
        right
            .total_score
            .cmp(&left.total_score)
            .then_with(|| left.record_id.cmp(&right.record_id))
    });
    let omitted_count = results.len().saturating_sub(request.maximum_results);
    results.truncate(request.maximum_results);

    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.memory.retrieval.v1");
    push_id(&mut bytes, &request.query_id);
    bytes.extend_from_slice(request.query_digest.as_array());
    bytes.extend_from_slice(request.snapshot_digest.as_array());
    for result in &results {
        push_id(&mut bytes, &result.record_id);
        bytes.extend_from_slice(result.record_digest.as_array());
        bytes.extend_from_slice(&result.total_score.raw().to_be_bytes());
        bytes.extend_from_slice(&result.lexical_score.raw().to_be_bytes());
        bytes.extend_from_slice(&result.graph_score.raw().to_be_bytes());
        bytes.extend_from_slice(&result.freshness_score.raw().to_be_bytes());
    }

    Ok(RetrievalReceipt {
        query_id: request.query_id.clone(),
        snapshot_digest: request.snapshot_digest,
        results,
        omitted_count,
        receipt_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;
