//! Strict data-only receipt checks. These hashes are not independent owner authority.
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryRevisionId;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::SourceRevisionId;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;

use super::NativeObservedTurnV1;
use super::Result;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Stored {
    pub(super) profile: String,
    pub(super) observation_digest: String,
    pub(super) record_sha256: Sha256Digest,
    pub(super) operation_digest: Sha256Digest,
    pub(super) mutation: Mutation,
    pub(super) cut: CognitiveRecoveryAnchor,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Mutation {
    pub(super) schema_version: u32,
    pub(super) namespace: String,
    pub(super) mutation_kind: String,
    pub(super) operation_digest: Sha256Digest,
    pub(super) input_payload_sha256: Sha256Digest,
    pub(super) source_content_sha256: Sha256Digest,
    pub(super) source_observed_at_unix_seconds: i64,
    pub(super) expected_predecessor_revision: Option<u64>,
    pub(super) owner_agent_id: AgentId,
    pub(super) authority_grant_digest: Sha256Digest,
    pub(super) authority_epoch: u64,
    pub(super) owner_epoch: u64,
    pub(super) lease_id: String,
    pub(super) generation: u64,
    pub(super) provenance_event_id: String,
    pub(super) provenance_outbox_id: String,
    pub(super) provenance_commit_event_id: String,
    pub(super) write_digest: Sha256Digest,
    pub(super) write: Write,
    pub(super) receipt_sha256: Sha256Digest,
    pub(super) external_effect: bool,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Write {
    pub(super) memory: Value,
    pub(super) source: Value,
    pub(super) projection: Projection,
}

// Keep the original v1 field order for its typed write checksum. A new field
// is rejected until this wire profile and its actual-writer controls are updated.
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Projection {
    generation: u64,
    fact_set_sha256: Sha256Digest,
    input_heads_sha256: Sha256Digest,
    output_sha256: Sha256Digest,
    generation_sha256: Sha256Digest,
    publication_sha256: Sha256Digest,
    entity_count: u64,
    relation_count: u64,
    node_count: u64,
    edge_count: u64,
}

#[derive(Serialize)]
struct ExpectedWrite<'a> {
    memory: &'a MemoryRevisionRecord,
    source: &'a SourceRevisionId,
    projection: &'a Projection,
}

pub(super) fn checked(
    value: Value,
    observed: &NativeObservedTurnV1,
    record: &str,
) -> Result<Stored> {
    let result: Stored = serde_json::from_value(value.clone())
        .map_err(|_| "dev owner returned an invalid receipt shape")?;
    if serde_json::to_value(&result)? != value {
        return Err("dev owner omitted or changed receipt fields".into());
    }
    let receipt = &result.mutation;
    // Sha256Digest deserialization preserves raw strings. Validate the reported
    // fields not otherwise fixed by the local observation or recomputed hashes.
    for digest in [
        &receipt.authority_grant_digest,
        &receipt.write.projection.fact_set_sha256,
        &receipt.write.projection.input_heads_sha256,
        &receipt.write.projection.output_sha256,
        &receipt.write.projection.generation_sha256,
        &receipt.write.projection.publication_sha256,
        &result.cut.schema_digest,
        &result.cut.state_digest,
    ] {
        Sha256Digest::parse(digest.as_str())
            .map_err(|_| "dev owner receipt contains an invalid digest")?;
    }
    let saved_at = receipt.source_observed_at_unix_seconds;
    let record_sha256 = Sha256Digest::for_bytes(record.as_bytes());
    if result.profile != "hepta.dev.owner-approved-native-record.v1"
        || result.observation_digest != observed.digest().to_string()
        || result.record_sha256 != record_sha256
        || receipt.owner_agent_id != *observed.owner()
        || receipt.generation != observed.generation()
        || saved_at <= 0
        || receipt.schema_version != 1
        || receipt.namespace != "production_cognitive_mutation"
        || receipt.mutation_kind != "remember"
        || receipt.expected_predecessor_revision.is_some()
        || receipt.authority_epoch == 0
        || receipt.owner_epoch == 0
        || receipt.lease_id.is_empty()
        || receipt.lease_id.len() > 128
        || receipt.lease_id.as_bytes().contains(&0)
        || receipt.external_effect
        || receipt.source_content_sha256 != record_sha256
        || receipt.write.projection.generation == 0
        || result.cut.owner_agent_id != *observed.owner()
        || result.cut.profile != "hepta:cognitive:exact-current-cut:v1"
    {
        return Err("dev owner receipt identity or persistence scope differs".into());
    }
    for id in [
        &receipt.provenance_event_id,
        &receipt.provenance_outbox_id,
        &receipt.provenance_commit_event_id,
    ] {
        if id.is_empty() || id.len() > 512 {
            return Err("dev owner provenance receipt identity differs".into());
        }
    }
    let source = SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::PersistedToolResult,
        event_key: format!("native-turn:{}", observed.digest()),
        content: record.as_bytes().to_vec(),
        observed_at_unix_seconds: saved_at,
    };
    let draft = MemoryDraft {
        stable_key: source.event_key.clone(),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: record.to_string(),
            verification: MemoryVerification::Provisional,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: saved_at,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    let source_id = source.expected_revision_id(observed.owner());
    let memory = MemoryRevisionRecord {
        id: MemoryRevisionId {
            memory_id: draft.expected_memory_id(observed.owner()),
            revision: 1,
        },
        scope: draft.revision.scope.clone(),
        content: draft.revision.content.clone(),
        content_sha256: record_sha256.clone(),
        verification: MemoryVerification::Provisional,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: saved_at,
        valid_to_unix_seconds: None,
        supersedes_revision: None,
        citations: vec![source_id.clone()],
    };
    let input = Sha256Digest::for_bytes(&serde_json::to_vec(&(
        "remember",
        &source,
        (&draft, &KgFactSetDraft::default()),
    ))?);
    let pending = Sha256Digest::for_bytes(&serde_json::to_vec(&(
        "hepta.dev.native-record-memory-operation.v1",
        observed.owner(),
        observed.generation(),
        saved_at,
        &record_sha256,
    ))?);
    if receipt.write.memory != serde_json::to_value(&memory)?
        || receipt.write.source != serde_json::to_value(&source_id)?
        || receipt.input_payload_sha256 != input
        || result.operation_digest != pending
    {
        return Err("dev owner returned a different Memory revision or operation".into());
    }
    let write_bytes = serde_json::to_vec(&ExpectedWrite {
        memory: &memory,
        source: &source_id,
        projection: &receipt.write.projection,
    })?;
    let operation = framed(
        b"hepta:production-cognitive-mutation-operation:v1",
        &[
            receipt.authority_grant_digest.as_str().as_bytes(),
            &receipt.authority_epoch.to_be_bytes(),
            &receipt.owner_epoch.to_be_bytes(),
            receipt.lease_id.as_bytes(),
            &receipt.generation.to_be_bytes(),
            b"remember",
            input.as_str().as_bytes(),
            &[0; 8],
        ],
    );
    if receipt.operation_digest != operation
        || receipt.write_digest
            != framed(
                b"hepta:production-cognitive-mutation-write:v1",
                &[&write_bytes],
            )
        || receipt.receipt_sha256 != checksum(receipt)
    {
        return Err("dev owner returned inconsistent complete receipt checksums".into());
    }
    Ok(result)
}

fn checksum(receipt: &Mutation) -> Sha256Digest {
    framed(
        b"hepta:production-cognitive-mutation-receipt:v1",
        &[
            &receipt.schema_version.to_be_bytes(),
            receipt.namespace.as_bytes(),
            receipt.mutation_kind.as_bytes(),
            receipt.operation_digest.as_str().as_bytes(),
            receipt.input_payload_sha256.as_str().as_bytes(),
            receipt.source_content_sha256.as_str().as_bytes(),
            &receipt.source_observed_at_unix_seconds.to_be_bytes(),
            &[0; 8],
            receipt.owner_agent_id.as_str().as_bytes(),
            receipt.authority_grant_digest.as_str().as_bytes(),
            &receipt.authority_epoch.to_be_bytes(),
            &receipt.owner_epoch.to_be_bytes(),
            receipt.lease_id.as_bytes(),
            &receipt.generation.to_be_bytes(),
            receipt.provenance_event_id.as_bytes(),
            receipt.provenance_outbox_id.as_bytes(),
            receipt.provenance_commit_event_id.as_bytes(),
            receipt.write_digest.as_str().as_bytes(),
        ],
    )
}

fn framed(domain: &[u8], parts: &[&[u8]]) -> Sha256Digest {
    let mut bytes = Vec::new();
    for part in std::iter::once(domain).chain(parts.iter().copied()) {
        bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
        bytes.extend_from_slice(part);
    }
    Sha256Digest::for_bytes(&bytes)
}
