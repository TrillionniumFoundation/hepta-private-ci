//! Loss-bounded, deletion-aware context compaction qualification.
//!
//! Compaction never rewrites or deletes source facts.  It selects provenance
//! references from one coherent Lane C snapshot, enforces record/byte/token
//! budgets, binds an immutable semantic payload generated for that exact
//! snapshot and emits the canonical Lane C checkpoint.  A checkpoint is not
//! selectable until an independently produced evaluation/attestation is bound
//! into a separate proof.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_cognitive_types::CognitiveSnapshot;
use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_cognitive_types::lane_c::CognitiveSnapshotKeyV1;
use codex_hepta_cognitive_types::lane_c::CompactCheckpointV2;
use codex_hepta_cognitive_types::lane_c::CompactionProofV2;
use codex_hepta_cognitive_types::lane_c::CompactionProofWitnessV1;
use codex_hepta_cognitive_types::lane_c::LaneCContractError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;

pub const MAX_QUALIFIED_COMPACTION_INPUTS: usize = 65_536;
pub const MAX_PROTECTED_COMPACTION_REFS: usize = 4_096;
pub const MAX_QUALIFIED_COMPACTION_BYTES: u64 = 64 * 1024 * 1024;
pub const MAX_QUALIFIED_COMPACTION_TOKENS: u64 = 8_000_000;
const POLICY_DOMAIN: &[u8] = b"hepta.compaction-policy.v3";
const CANDIDATE_DOMAIN: &[u8] = b"hepta.compaction-candidate.v3";
const SEMANTIC_PAYLOAD_DOMAIN: &[u8] = b"hepta.compaction-semantic-payload.v2";
const INPUT_DOMAIN: &[u8] = b"hepta.compaction-input.v3";
const SUPPORT_MANIFEST_DOMAIN: &[u8] = b"hepta.compaction-support-manifest.v3";
const OMITTED_DOMAIN: &[u8] = b"hepta.compaction-omitted.v3";
const LOSS_REPORT_DOMAIN: &[u8] = b"hepta.compaction-loss-report.v3";
const TOKENIZATION_RECEIPT_DOMAIN: &[u8] = b"hepta.compaction-tokenization-receipt.v1";
const QUALIFICATION_DOMAIN: &[u8] = b"hepta.compaction-qualification.v3";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionPolicyV3 {
    pub policy_id: StableId,
    pub algorithm_digest: Digest32,
    pub compatibility_digest: Digest32,
    pub tokenizer_digest: Digest32,
    pub tokenizer_implementation_digest: Digest32,
    pub maximum_retained_records: u32,
    pub maximum_retained_bytes: u64,
    pub maximum_retained_tokens: u64,
    pub maximum_payload_bytes: u64,
    pub maximum_payload_tokens: u64,
    pub protected_record_ids: Vec<StableId>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedTokenizerV1 {
    pub tokenizer_digest: Digest32,
    pub implementation_digest: Digest32,
    pub attestation_digest: Digest32,
    pub verifying_key: [u8; 32],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TokenizationReceiptV1 {
    pub subject_digest: Digest32,
    pub tokenizer_digest: Digest32,
    pub tokenizer_implementation_digest: Digest32,
    pub encoded_bytes: u64,
    pub token_count: u64,
    pub signature: [u8; 64],
}

/// One source record plus deterministic resource accounting supplied by the
/// snapshot/tokenizer owner.  Byte/token costs are part of the support
/// manifest; callers cannot change them without changing candidate identity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionInputRecordV3 {
    pub record: MemoryRecord,
    pub retention_priority: u32,
    pub retention_reason_digest: Digest32,
    pub encoded_bytes: u64,
    pub token_count: u64,
    pub tokenization_receipt: TokenizationReceiptV1,
}

/// Immutable semantic context artifact produced outside this pure kernel.
///
/// The engine does not invoke a model or invent semantic content.  It requires
/// a generator receipt for the exact source snapshot, tokenizer and output
/// cost, then binds those facts into the candidate/checkpoint.  Independent
/// reconstruction/holdout evaluation is still required before proof.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionSemanticPayloadV2 {
    pub source_snapshot_digest: Digest32,
    pub source_memory_snapshot_digest: Digest32,
    pub payload_digest: Digest32,
    pub payload: Vec<u8>,
    pub generator_implementation_digest: Digest32,
    pub generator_receipt_digest: Digest32,
    pub tokenizer_digest: Digest32,
    pub encoded_bytes: u64,
    pub token_count: u64,
    pub tokenization_receipt: TokenizationReceiptV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionLossReportV3 {
    pub source_current_heads: u64,
    pub live_source_heads: u64,
    pub retained_records: u64,
    pub omitted_live_records: u64,
    pub deleted_records: u64,
    pub protected_live_records: u64,
    pub protected_retained_records: u64,
    pub protected_deleted_records: u64,
    pub live_source_bytes: u64,
    pub retained_bytes: u64,
    pub omitted_live_bytes: u64,
    pub live_source_tokens: u64,
    pub retained_tokens: u64,
    pub omitted_live_tokens: u64,
    pub loss_report_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QualifiedCompactionCandidateV3 {
    source_snapshot: CognitiveSnapshotKeyV1,
    source_memory_snapshot_digest: Digest32,
    policy: CompactionPolicyV3,
    semantic_payload: CompactionSemanticPayloadV2,
    tokenizer_attestation_digest: Digest32,
    tokenizer_key_digest: Digest32,
    retained_records: Vec<MemoryRecord>,
    retained_input_digests: Vec<Digest32>,
    omitted_input_digests: Vec<Digest32>,
    deleted_input_digests: Vec<Digest32>,
    checkpoint: CompactCheckpointV2,
    loss_report: CompactionLossReportV3,
    candidate_digest: Digest32,
    authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedCompactionEvaluatorV1 {
    pub evaluator_id: StableId,
    pub implementation_digest: Digest32,
    pub attestation_digest: Digest32,
    pub verifying_key: [u8; 32],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionQualificationV3 {
    pub tokenizer_implementation_digest: Digest32,
    pub tokenizer_attestation_digest: Digest32,
    pub tokenizer_key_digest: Digest32,
    pub evaluator_id: StableId,
    pub evaluator_implementation_digest: Digest32,
    pub evaluation_artifact_digest: Digest32,
    pub attestation_digest: Digest32,
    pub retained_query_suite_digest: Digest32,
    pub reconstruction_obligation_digest: Digest32,
    pub contradiction_holdout_digest: Digest32,
    pub retained_queries_passed: bool,
    pub reconstruction_passed: bool,
    pub contradictions_preserved: bool,
    pub deletion_non_resurrection_passed: bool,
    pub signature: [u8; 64],
}

fn validate_lineage(
    record_id: &StableId,
    lineage: &[CompactionInputRecordV3],
) -> Result<(), QualifiedCompactionError> {
    let mut previous: Option<&MemoryRecord> = None;
    let mut tombstone_seen = false;
    for input in lineage {
        let record = &input.record;
        match previous {
            None => {
                if record.revision.get() != 1 || record.predecessor_digest.is_some() {
                    return Err(QualifiedCompactionError::BrokenLineage(
                        record_id.to_string(),
                    ));
                }
            }
            Some(previous) => {
                if record.revision.get() != previous.revision.get().saturating_add(1)
                    || record.predecessor_digest != Some(previous.record_digest())
                {
                    return Err(QualifiedCompactionError::BrokenLineage(
                        record_id.to_string(),
                    ));
                }
            }
        }
        if tombstone_seen && record.state == RecordState::Live {
            return Err(QualifiedCompactionError::ResurrectionDenied(
                record_id.to_string(),
            ));
        }
        tombstone_seen |= record.state == RecordState::Tombstone;
        previous = Some(record);
    }
    Ok(())
}

fn digest_digests(domain: &[u8], digests: &[Digest32]) -> Digest32 {
    let mut digests = digests.to_vec();
    digests.sort();
    let mut bytes = Vec::new();
    bytes.extend_from_slice(domain);
    push_len(&mut bytes, digests.len());
    for digest in digests {
        push_digest(&mut bytes, digest);
    }
    Digest32::of_bytes(&bytes)
}

fn ensure_unique_ids(values: &[StableId]) -> Result<(), QualifiedCompactionError> {
    let mut seen = BTreeSet::new();
    for value in values {
        if !seen.insert(value.clone()) {
            return Err(QualifiedCompactionError::DuplicateProtectedReference(
                value.to_string(),
            ));
        }
    }
    Ok(())
}

fn checked_add(left: u64, right: u64) -> Result<u64, QualifiedCompactionError> {
    left.checked_add(right)
        .ok_or(QualifiedCompactionError::Arithmetic)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum QualifiedCompactionError {
    Contract(LaneCContractError),
    EmptyDigest(&'static str),
    DigestMismatch(&'static str),
    InvalidRetentionLimit,
    InvalidBudget,
    InputLimitExceeded,
    ProtectedReferenceLimitExceeded,
    DuplicateProtectedReference(String),
    ProtectedReferenceMissing(String),
    ProtectedReferencesExceedCapacity,
    ProtectedReferenceLost,
    InvalidLossAccounting,
    InvalidRecord(String),
    InvalidSourceSnapshot(String),
    SourceSnapshotNotHeadOnly(String),
    SourceSnapshotCoverageMismatch,
    SourceSnapshotRecordMismatch(String),
    InvalidInputCost(String),
    InvalidTokenizationCost,
    InvalidTokenizerKey,
    InvalidTokenizerSignature,
    TokenizationSubjectMismatch,
    TokenizationCostMismatch,
    InvalidSemanticPayloadCost,
    SemanticPayloadDigestMismatch,
    PayloadBudgetExceeded,
    RetentionBudgetExceeded,
    EmptyLineage,
    BrokenLineage(String),
    ResurrectionDenied(String),
    TombstoneRetained(String),
    DuplicateRetainedRecord(String),
    SnapshotMismatch,
    CheckpointGenerationMismatch,
    SemanticSnapshotMismatch,
    SemanticMemorySnapshotMismatch,
    SourceMemorySnapshotMismatch,
    TokenizerMismatch,
    PolicyCheckpointMismatch,
    SemanticPayloadMismatch,
    InvalidCheckpointIdentity,
    InvalidEvaluatorKey,
    InvalidEvaluatorSignature,
    EvaluatorMismatch,
    RetainedQueryRegression,
    ReconstructionFailed,
    ContradictionLoss,
    DeletionNonResurrectionFailed,
    AuthorityGranted,
    Arithmetic,
}

impl fmt::Display for QualifiedCompactionError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for QualifiedCompactionError {}

fn ensure_digest(name: &'static str, digest: Digest32) -> Result<(), QualifiedCompactionError> {
    if digest.is_zero() {
        return Err(QualifiedCompactionError::EmptyDigest(name));
    }
    Ok(())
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

#[cfg(test)]
#[path = "qualified_tests.rs"]
mod tests;

#[path = "qualified/candidate.rs"]
mod candidate;
#[path = "qualified/qualification.rs"]
mod qualification;
#[path = "qualified/resources.rs"]
mod resources;
pub use qualification::prove_compaction;
#[path = "qualified/build.rs"]
mod build;
pub use build::build_qualified_candidate;
