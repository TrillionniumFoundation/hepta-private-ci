//! Durable, crash-atomic ownership for qualified compaction artifacts.
//!
//! The pure kernel remains deterministic and authority-free. This module owns
//! publication metadata, immutable artifact images, the active checkpoint CAS,
//! a local outbox, trust-enrollment history and restart verification. It never
//! rewrites source memory facts.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use sha2::Digest;
use sha2::Sha256;
use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;

use crate::trusted::CompactionTrustRoleV1;
use crate::trusted::QualifiedCompactionCandidateV3;
use crate::trusted::TrustEnrollmentV1;
use crate::trusted::TrustedCompactionProofV1;

pub const DURABLE_COMPACTION_SCHEMA_VERSION: u32 = 1;
pub const MEMORY_CHECKPOINT_COORDINATOR_CALLER: &str = "memory.checkpoint-coordinator.v1";
pub const MAX_DURABLE_COMPACTION_ARTIFACT_BYTES: usize = 64 * 1024 * 1024;
pub const MAX_DURABLE_COMPACTION_OUTBOX_PAYLOAD_BYTES: usize = 1024 * 1024;
const PUBLICATION_DOMAIN: &[u8] = b"hepta.compaction.durable-publication.v1\0";
const SOURCE_RETENTION_DOMAIN: &[u8] = b"hepta.compaction.source-retention-fence.v1\0";
const OUTBOX_DOMAIN: &[u8] = b"hepta.compaction.outbox.v1\0";
const REVOCATION_DOMAIN: &[u8] = b"hepta.compaction.checkpoint-revocation.v1\0";

#[derive(Debug, thiserror::Error)]
pub enum DurableCompactionError {
    #[error("invalid durable compaction input: {0}")]
    Invalid(String),
    #[error("durable compaction CAS conflict: {0}")]
    Conflict(String),
    #[error("durable compaction store is corrupt: {0}")]
    Corrupt(String),
    #[error("durable compaction capacity exceeded: {0}")]
    Capacity(String),
    #[error(transparent)]
    Sql(#[from] sqlx::Error),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionArtifactImagesV1 {
    pub candidate_image: Vec<u8>,
    pub evaluation_image: Vec<u8>,
    pub proof_image: Vec<u8>,
    pub checkpoint_image: Vec<u8>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionTrustSetV1 {
    pub selector: TrustEnrollmentV1,
    pub generator: TrustEnrollmentV1,
    pub tokenizer: TrustEnrollmentV1,
    pub evaluator: TrustEnrollmentV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionBundleV1 {
    owner_id: String,
    idempotency_key: String,
    scope_id: String,
    purpose_id: String,
    generation: u64,
    predecessor_checkpoint_digest: Option<Digest32>,
    source_snapshot_digest: Digest32,
    source_memory_snapshot_digest: Digest32,
    source_retention_fence_digest: Digest32,
    retain_source_until_unix_seconds: u64,
    policy_digest: Digest32,
    candidate_digest: Digest32,
    payload_digest: Digest32,
    payload: Vec<u8>,
    payload_tokens: u64,
    evaluation_digest: Digest32,
    proof_digest: Digest32,
    checkpoint_digest: Digest32,
    selection_receipt_digest: Digest32,
    generation_receipt_digest: Digest32,
    trusted_proof: TrustedCompactionProofV1,
    trust: DurableCompactionTrustSetV1,
    images: CompactionArtifactImagesV1,
    publication_digest: Digest32,
    accepted_at_unix_seconds: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DurableCompactionDisposition {
    Inserted,
    Unchanged,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionPublicationReceiptV1 {
    pub schema_version: u32,
    pub caller: String,
    pub owner_id: String,
    pub idempotency_key: String,
    pub scope_id: String,
    pub purpose_id: String,
    pub generation: u64,
    pub checkpoint_digest: Digest32,
    pub publication_digest: Digest32,
    pub outbox_event_id: Digest32,
    pub disposition: DurableCompactionDisposition,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionSelectionV1 {
    pub owner_id: String,
    pub scope_id: String,
    pub purpose_id: String,
    pub generation: u64,
    pub checkpoint_digest: Digest32,
    pub predecessor_checkpoint_digest: Option<Digest32>,
    pub source_snapshot_digest: Digest32,
    pub source_memory_snapshot_digest: Digest32,
    pub candidate_digest: Digest32,
    pub payload_digest: Digest32,
    pub proof_digest: Digest32,
    pub publication_digest: Digest32,
    pub payload: Vec<u8>,
    pub proof_image: Vec<u8>,
    pub checkpoint_image: Vec<u8>,
    pub fell_back_from_revoked_head: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionOutboxEventV1 {
    pub event_id: Digest32,
    pub publication_digest: Digest32,
    pub event_kind: String,
    pub payload: Vec<u8>,
    pub attempt_count: u32,
    pub claim_token: String,
}

#[derive(Clone)]
pub struct DurableCompactionStoreV1 {
    owner_id: String,
    pool: SqlitePool,
}

fn trust_role_name(role: CompactionTrustRoleV1) -> &'static str {
    match role {
        CompactionTrustRoleV1::RetentionSelector => "retention-selector",
        CompactionTrustRoleV1::SemanticGenerator => "semantic-generator",
        CompactionTrustRoleV1::Tokenizer => "tokenizer",
        CompactionTrustRoleV1::Evaluator => "evaluator",
    }
}

fn outbox_payload(bundle: &DurableCompactionBundleV1) -> Vec<u8> {
    format!(
        "{}:{}:{}:{}:{}",
        bundle.scope_id,
        bundle.purpose_id,
        bundle.generation,
        bundle.checkpoint_digest,
        bundle.publication_digest
    )
    .into_bytes()
}

fn outbox_event_id(publication_digest: Digest32, event_kind: &str) -> Digest32 {
    digest_parts(
        OUTBOX_DOMAIN,
        &[
            publication_digest.to_string().as_bytes(),
            event_kind.as_bytes(),
        ],
    )
}

fn source_retention_fence_digest(
    owner_id: &str,
    scope_id: &str,
    purpose_id: &str,
    snapshot_digest: Digest32,
    memory_digest: Digest32,
    generation: u64,
    retain_until: u64,
) -> Digest32 {
    digest_parts(
        SOURCE_RETENTION_DOMAIN,
        &[
            owner_id.as_bytes(),
            scope_id.as_bytes(),
            purpose_id.as_bytes(),
            snapshot_digest.to_string().as_bytes(),
            memory_digest.to_string().as_bytes(),
            &generation.to_be_bytes(),
            &retain_until.to_be_bytes(),
        ],
    )
}

#[allow(clippy::too_many_arguments)]
fn publication_digest(
    owner_id: &str,
    idempotency_key: &str,
    scope_id: &str,
    purpose_id: &str,
    generation: u64,
    predecessor: Option<Digest32>,
    source_snapshot: Digest32,
    source_memory: Digest32,
    source_retention: Digest32,
    policy: Digest32,
    candidate: Digest32,
    payload: Digest32,
    evaluation: Digest32,
    proof: Digest32,
    checkpoint: Digest32,
    selection_receipt: Digest32,
    generation_receipt: Digest32,
    trust: &DurableCompactionTrustSetV1,
    images: &CompactionArtifactImagesV1,
    accepted_at: u64,
) -> Digest32 {
    let predecessor_text = predecessor
        .map(|value| value.to_string())
        .unwrap_or_default();
    let generation_bytes = generation.to_be_bytes();
    let accepted_bytes = accepted_at.to_be_bytes();
    let image_digests = [
        Digest32::of_bytes(&images.candidate_image),
        Digest32::of_bytes(&images.evaluation_image),
        Digest32::of_bytes(&images.proof_image),
        Digest32::of_bytes(&images.checkpoint_image),
    ];
    let owned = [
        source_snapshot.to_string(),
        source_memory.to_string(),
        source_retention.to_string(),
        policy.to_string(),
        candidate.to_string(),
        payload.to_string(),
        evaluation.to_string(),
        proof.to_string(),
        checkpoint.to_string(),
        selection_receipt.to_string(),
        generation_receipt.to_string(),
        trust.selector.identity_digest().to_string(),
        trust.generator.identity_digest().to_string(),
        trust.tokenizer.identity_digest().to_string(),
        trust.evaluator.identity_digest().to_string(),
        image_digests[0].to_string(),
        image_digests[1].to_string(),
        image_digests[2].to_string(),
        image_digests[3].to_string(),
    ];
    let mut parts: Vec<&[u8]> = vec![
        owner_id.as_bytes(),
        idempotency_key.as_bytes(),
        scope_id.as_bytes(),
        purpose_id.as_bytes(),
        &generation_bytes,
        predecessor_text.as_bytes(),
    ];
    parts.extend(owned.iter().map(String::as_bytes));
    parts.push(&accepted_bytes);
    digest_parts(PUBLICATION_DOMAIN, &parts)
}

fn digest_parts(domain: &[u8], parts: &[&[u8]]) -> Digest32 {
    let mut hasher = Sha256::new();
    hasher.update(domain);
    for part in parts {
        hasher.update((part.len() as u64).to_be_bytes());
        hasher.update(part);
    }
    let output = hasher.finalize();
    let mut digest = [0_u8; 32];
    digest.copy_from_slice(&output);
    Digest32::from_array(digest)
}

fn validate_text_identity(name: &str, value: &str) -> Result<(), DurableCompactionError> {
    if value.trim() != value
        || value.is_empty()
        || value.len() > 128
        || value.as_bytes().contains(&0)
    {
        return Err(invalid(format!(
            "{name} must contain 1..=128 canonical bytes"
        )));
    }
    Ok(())
}

fn ensure_digest(value: Digest32, name: &str) -> Result<(), DurableCompactionError> {
    if value.is_zero() {
        return Err(invalid(format!("{name} digest must be non-zero")));
    }
    Ok(())
}

fn parse_digest(value: &str, name: &str) -> Result<Digest32, DurableCompactionError> {
    value
        .parse()
        .map_err(|error| corrupt(format!("invalid {name} digest: {error}")))
}

fn to_i64(value: u64, name: &str) -> Result<i64, DurableCompactionError> {
    i64::try_from(value).map_err(|_| invalid(format!("{name} exceeds SQLite integer range")))
}

fn from_i64(value: i64, name: &str) -> Result<u64, DurableCompactionError> {
    u64::try_from(value).map_err(|_| corrupt(format!("persisted {name} is negative")))
}

fn invalid(message: impl Into<String>) -> DurableCompactionError {
    DurableCompactionError::Invalid(message.into())
}

fn conflict(message: impl Into<String>) -> DurableCompactionError {
    DurableCompactionError::Conflict(message.into())
}

fn corrupt(message: impl Into<String>) -> DurableCompactionError {
    DurableCompactionError::Corrupt(message.into())
}

#[cfg(test)]
#[path = "durable_tests.rs"]
mod tests;

#[path = "durable_owner.rs"]
pub(super) mod owner;

#[path = "durable/publication_storage.rs"]
mod publication_storage;
#[path = "durable/store.rs"]
mod store;
#[path = "durable/validation.rs"]
mod validation;
use publication_storage::advance_active_checkpoint;
use publication_storage::insert_candidate;
use publication_storage::insert_checkpoint;
use publication_storage::insert_evaluation;
use publication_storage::insert_payload;
use publication_storage::insert_proof;
use publication_storage::persist_trust_enrollment;
#[path = "durable/recovery_storage.rs"]
mod recovery_storage;
use recovery_storage::decode_selection;
use recovery_storage::insert_outbox;
use recovery_storage::insert_outbox_raw;
use recovery_storage::verify_active_rows;
use recovery_storage::verify_payload_rows;
