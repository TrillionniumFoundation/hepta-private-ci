//! Canonical production facade for durable compaction checkpoints.
//!
//! The lower-level SQLite owner remains an implementation detail. External
//! callers can publish only a sealed `VerifiedCompactionPublicationV1` that was
//! reconstructed against a root-authenticated trust manifest. Reopen performs
//! the same cryptographic and semantic verification before returning a
//! checkpoint to a product caller.

use crate::trusted::durable::owner::DurableCompactionStoreV1;
use crate::trusted::owner_fence::OwnerWriteFenceV2;
use std::collections::BTreeMap;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::trusted::CompactionAdmissionErrorV1;
use crate::trusted::CompactionNonceBindingV1;
use crate::trusted::CompactionPublicationRequestV1;
use crate::trusted::CompactionTrustRoleV1;
use crate::trusted::CompactionTrustedPrincipalV1;
use crate::trusted::VerifiedCompactionPublicationV1;
use crate::trusted::VerifiedCompactionTrustRegistryV1;
use crate::trusted::archive_codec::Decoder;
use crate::trusted::archive_codec::Encoder;
use crate::trusted::archive_codec::Wire;
use crate::trusted::archive_codec::WireError;
use crate::trusted::durable::CompactionArtifactImagesV1;
use crate::trusted::durable::DurableCompactionBundleV1;
use crate::trusted::durable::DurableCompactionDisposition;
use crate::trusted::durable::DurableCompactionError;
use crate::trusted::durable::DurableCompactionOutboxEventV1;
use crate::trusted::durable::DurableCompactionPublicationReceiptV1;
use crate::trusted::durable::DurableCompactionTrustSetV1;

pub const MEMORY_CHECKPOINT_COORDINATOR_CALLER_V2: &str = "memory.checkpoint-coordinator.v2";

const FULL_ARCHIVE_DOMAIN: &[u8] = b"hepta.compaction.publication-archive.v1\0";
const COMPACT_ARCHIVE_DOMAIN: &[u8] = b"hepta.compaction.durable-publication-archive.v2\0";

#[derive(Debug, thiserror::Error)]
pub enum CompactionCoordinatorErrorV2 {
    #[error(transparent)]
    Durable(#[from] DurableCompactionError),
    #[error(transparent)]
    Admission(#[from] CompactionAdmissionErrorV1),
    #[error("invalid compaction coordinator input: {0}")]
    Invalid(&'static str),
    #[error("durable compaction publication is corrupt: {0}")]
    Corrupt(&'static str),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CompactionPublicationMetricsV2 {
    pub payload_bytes: u64,
    pub durable_archive_bytes: u64,
    pub observed_clone_bytes: u64,
    pub observed_content_hashes: u32,
    pub publish_latency_micros: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionPublicationReceiptV2 {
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
    pub metrics: CompactionPublicationMetricsV2,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CompactionReopenMetricsV2 {
    pub payload_bytes: u64,
    pub durable_archive_bytes: u64,
    pub observed_content_hashes: u32,
    pub reopen_latency_micros: u64,
}

#[derive(Clone, Debug)]
pub struct VerifiedCompactionSelectionV2 {
    owner_id: String,
    scope_id: String,
    purpose_id: String,
    generation: u64,
    checkpoint_digest: Digest32,
    publication_digest: Digest32,
    fell_back_from_revoked_head: bool,
    metrics: CompactionReopenMetricsV2,
    publication: VerifiedCompactionPublicationV1,
}

/// The only public durable owner for compaction checkpoints.
///
/// `manifest_chain` is ordered oldest to newest. Each manifest is verified
/// against the same out-of-band root pin and every successor is checked against
/// its exact predecessor. The final manifest must be current at `now`.
#[derive(Clone)]
pub struct MemoryCheckpointCoordinatorV2 {
    store: DurableCompactionStoreV1,
    pinned_root_key: [u8; 32],
    registries: BTreeMap<String, VerifiedCompactionTrustRegistryV1>,
    active_registry_digest: Digest32,
}

fn wrap_receipt(
    receipt: DurableCompactionPublicationReceiptV1,
    metrics: CompactionPublicationMetricsV2,
) -> CompactionPublicationReceiptV2 {
    CompactionPublicationReceiptV2 {
        schema_version: 2,
        caller: MEMORY_CHECKPOINT_COORDINATOR_CALLER_V2.to_string(),
        owner_id: receipt.owner_id,
        idempotency_key: receipt.idempotency_key,
        scope_id: receipt.scope_id,
        purpose_id: receipt.purpose_id,
        generation: receipt.generation,
        checkpoint_digest: receipt.checkpoint_digest,
        publication_digest: receipt.publication_digest,
        outbox_event_id: receipt.outbox_event_id,
        disposition: receipt.disposition,
        metrics,
    }
}

fn principal_for<'a>(
    registry: &'a VerifiedCompactionTrustRegistryV1,
    bindings: &[CompactionNonceBindingV1; 4],
    role: CompactionTrustRoleV1,
) -> Result<&'a CompactionTrustedPrincipalV1, CompactionCoordinatorErrorV2> {
    let binding = binding_for(bindings, role)?;
    Ok(registry.lookup(role, &binding.key_id, binding.trust_epoch)?)
}

fn binding_for(
    bindings: &[CompactionNonceBindingV1; 4],
    role: CompactionTrustRoleV1,
) -> Result<&CompactionNonceBindingV1, CompactionCoordinatorErrorV2> {
    bindings.iter().find(|binding| binding.role == role).ok_or(
        CompactionCoordinatorErrorV2::Corrupt("verified publication lacks one required trust role"),
    )
}

struct ArchiveParts {
    owner_id: StableId,
    root_key_digest: Digest32,
    registry_digest: Digest32,
    accepted_at_unix_seconds: u64,
    request: CompactionPublicationRequestV1,
    request_digest: Digest32,
    candidate_digest: Digest32,
    checkpoint_digest: Digest32,
    proof_digest: Digest32,
}

fn compact_archive(
    archive: &[u8],
    publication: &VerifiedCompactionPublicationV1,
) -> Result<Vec<u8>, CompactionCoordinatorErrorV2> {
    let mut parts = decode_archive(archive, FULL_ARCHIVE_DOMAIN)?;
    if parts.owner_id != *publication.owner_id()
        || parts.root_key_digest != publication.root_key_digest()
        || parts.registry_digest != publication.registry_digest()
        || parts.accepted_at_unix_seconds != publication.accepted_at_unix_seconds()
        || parts.request_digest != publication.request_digest()
        || parts.candidate_digest != publication.candidate().candidate_digest()
        || parts.checkpoint_digest != publication.candidate().checkpoint().checkpoint_digest
        || parts.proof_digest != publication.proof().proof.proof_digest
    {
        return Err(CompactionCoordinatorErrorV2::Corrupt(
            "verified archive fields differ from the sealed publication",
        ));
    }
    parts.request.evidence.semantic_payload.payload.clear();
    encode_archive(&parts, COMPACT_ARCHIVE_DOMAIN)
}

fn expand_archive(
    compact_archive: &[u8],
    payload: &[u8],
) -> Result<Vec<u8>, CompactionCoordinatorErrorV2> {
    let mut parts = decode_archive(compact_archive, COMPACT_ARCHIVE_DOMAIN)?;
    if !parts.request.evidence.semantic_payload.payload.is_empty() {
        return Err(CompactionCoordinatorErrorV2::Corrupt(
            "durable metadata archive unexpectedly embeds payload bytes",
        ));
    }
    if Digest32::of_bytes(payload) != parts.request.evidence.semantic_payload.payload_digest {
        return Err(CompactionCoordinatorErrorV2::Corrupt(
            "durable payload differs from the archived request digest",
        ));
    }
    parts.request.evidence.semantic_payload.payload = payload.to_vec();
    encode_archive(&parts, FULL_ARCHIVE_DOMAIN)
}

fn registry_digest_from_compact_archive(
    compact_archive: &[u8],
) -> Result<Digest32, CompactionCoordinatorErrorV2> {
    Ok(decode_archive(compact_archive, COMPACT_ARCHIVE_DOMAIN)?.registry_digest)
}

fn decode_archive(
    bytes: &[u8],
    domain: &[u8],
) -> Result<ArchiveParts, CompactionCoordinatorErrorV2> {
    let mut input = Decoder::new(bytes, domain).map_err(encoding_error)?;
    if u32::read(&mut input).map_err(encoding_error)? != 1 {
        return Err(CompactionCoordinatorErrorV2::Corrupt(
            "unsupported publication archive schema",
        ));
    }
    let parts = ArchiveParts {
        owner_id: StableId::read(&mut input).map_err(encoding_error)?,
        root_key_digest: Digest32::read(&mut input).map_err(encoding_error)?,
        registry_digest: Digest32::read(&mut input).map_err(encoding_error)?,
        accepted_at_unix_seconds: u64::read(&mut input).map_err(encoding_error)?,
        request: CompactionPublicationRequestV1::read(&mut input).map_err(encoding_error)?,
        request_digest: Digest32::read(&mut input).map_err(encoding_error)?,
        candidate_digest: Digest32::read(&mut input).map_err(encoding_error)?,
        checkpoint_digest: Digest32::read(&mut input).map_err(encoding_error)?,
        proof_digest: Digest32::read(&mut input).map_err(encoding_error)?,
    };
    input.finish().map_err(encoding_error)?;
    Ok(parts)
}

fn encode_archive(
    parts: &ArchiveParts,
    domain: &[u8],
) -> Result<Vec<u8>, CompactionCoordinatorErrorV2> {
    let mut output = Encoder::new(domain).map_err(encoding_error)?;
    1_u32.write(&mut output).map_err(encoding_error)?;
    parts.owner_id.write(&mut output).map_err(encoding_error)?;
    parts
        .root_key_digest
        .write(&mut output)
        .map_err(encoding_error)?;
    parts
        .registry_digest
        .write(&mut output)
        .map_err(encoding_error)?;
    parts
        .accepted_at_unix_seconds
        .write(&mut output)
        .map_err(encoding_error)?;
    parts.request.write(&mut output).map_err(encoding_error)?;
    parts
        .request_digest
        .write(&mut output)
        .map_err(encoding_error)?;
    parts
        .candidate_digest
        .write(&mut output)
        .map_err(encoding_error)?;
    parts
        .checkpoint_digest
        .write(&mut output)
        .map_err(encoding_error)?;
    parts
        .proof_digest
        .write(&mut output)
        .map_err(encoding_error)?;
    Ok(output.finish())
}

fn encoding_error(error: WireError) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Corrupt(error.0)
}

fn saturating_micros(value: u128) -> u64 {
    u64::try_from(value).unwrap_or(u64::MAX)
}

#[path = "coordinator/operations.rs"]
mod operations;
