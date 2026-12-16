//! In-memory provider request material and its durable identity.
use super::AgentdProviderBoundPromptRuntimeErrorV2;
use super::ProviderBoundDispatchDispositionV2;
use super::ProviderBoundRuntimeEntryV2;
use super::STAGE_DOMAIN;
use super::ensure_digest;
use super::push_id;
use super::push_u64;
use codex_hepta_context_compiler::provider_bound::MAX_PROVIDER_REQUEST_BYTES_V2;
use codex_hepta_intelligence::PreparedProviderBoundPromptV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::fmt;

#[derive(Clone, Eq, PartialEq)]
pub struct ProviderBoundPromptStageV2 {
    pub(super) dispatch_id: StableId,
    pub(super) generation: u64,
    pub(super) bundle_digest: Digest32,
    pub(super) canonical_serialization_proof_digest: Digest32,
    pub(super) canonical_payload_digest: Digest32,
    pub(super) attachment_digest: Digest32,
    pub(super) snapshot_successor_digest: Digest32,
    pub(super) preparation_digest: Digest32,
    pub(super) provider_request_digest: Digest32,
    pub(super) provider_request_coverage_digest: Digest32,
    pub(super) wire_semantic_digest: Digest32,
    pub(super) tokenizer_identity_digest: Digest32,
    pub(super) tokenizer_attestation_digest: Digest32,
    pub(super) exact_token_count: u64,
    pub(super) exact_request_bytes_len: u64,
    pub(super) exact_request_bytes: Option<Vec<u8>>,
    pub(super) stage_digest: Digest32,
}

impl ProviderBoundPromptStageV2 {
    pub fn from_prepared(
        dispatch_id: StableId,
        generation: u64,
        prepared: &PreparedProviderBoundPromptV2,
    ) -> Result<Self, AgentdProviderBoundPromptRuntimeErrorV2> {
        if prepared.authority().grants_any() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::SourceAuthorityGranted);
        }
        let mut stage = Self {
            dispatch_id,
            generation,
            bundle_digest: prepared.bundle_digest(),
            canonical_serialization_proof_digest: prepared.canonical_serialization().proof_digest(),
            canonical_payload_digest: prepared
                .canonical_serialization()
                .canonical_payload()
                .coverage()
                .payload_digest(),
            attachment_digest: prepared.attachment().attachment_digest(),
            snapshot_successor_digest: prepared.snapshot_successor().chain_digest(),
            preparation_digest: prepared.preparation().preparation_digest(),
            provider_request_digest: prepared.provider_request().request_digest(),
            provider_request_coverage_digest: prepared.provider_request().coverage_digest(),
            wire_semantic_digest: prepared.final_tokenization().wire_semantic_digest(),
            tokenizer_identity_digest: prepared.final_tokenization().tokenizer_identity().digest(),
            tokenizer_attestation_digest: prepared.final_tokenization().attestation_digest(),
            exact_token_count: prepared.final_tokenization().token_count(),
            exact_request_bytes_len: u64::try_from(prepared.provider_request().bytes().len())
                .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::RequestTooLarge)?,
            exact_request_bytes: Some(prepared.provider_request().bytes().to_vec()),
            stage_digest: Digest32::ZERO,
        };
        stage.stage_digest = stage.compute_digest();
        stage.validate()?;
        Ok(stage)
    }

    #[must_use]
    pub const fn dispatch_id(&self) -> &StableId {
        &self.dispatch_id
    }

    #[must_use]
    pub const fn generation(&self) -> u64 {
        self.generation
    }

    #[must_use]
    pub const fn bundle_digest(&self) -> Digest32 {
        self.bundle_digest
    }

    #[must_use]
    pub const fn preparation_digest(&self) -> Digest32 {
        self.preparation_digest
    }

    #[must_use]
    pub const fn provider_request_digest(&self) -> Digest32 {
        self.provider_request_digest
    }

    #[must_use]
    pub const fn tokenizer_attestation_digest(&self) -> Digest32 {
        self.tokenizer_attestation_digest
    }

    #[must_use]
    pub const fn exact_token_count(&self) -> u64 {
        self.exact_token_count
    }

    #[must_use]
    /// In-memory request material, absent after dispatch or durable recovery.
    pub fn exact_request_bytes(&self) -> Option<&[u8]> {
        self.exact_request_bytes.as_deref()
    }

    #[must_use]
    pub const fn stage_digest(&self) -> Digest32 {
        self.stage_digest
    }

    pub(super) fn validate(&self) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
        if self.dispatch_id.as_str().is_empty() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::InvalidDispatchId);
        }
        if self.generation == 0 {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::InvalidGeneration);
        }
        for (name, digest) in [
            ("bundle", self.bundle_digest),
            (
                "canonical_serialization_proof",
                self.canonical_serialization_proof_digest,
            ),
            ("canonical_payload", self.canonical_payload_digest),
            ("attachment", self.attachment_digest),
            ("snapshot_successor", self.snapshot_successor_digest),
            ("preparation", self.preparation_digest),
            ("provider_request", self.provider_request_digest),
            (
                "provider_request_coverage",
                self.provider_request_coverage_digest,
            ),
            ("wire_semantic", self.wire_semantic_digest),
            ("tokenizer_identity", self.tokenizer_identity_digest),
            ("tokenizer_attestation", self.tokenizer_attestation_digest),
            ("stage", self.stage_digest),
        ] {
            ensure_digest(name, digest)?;
        }
        if self.exact_request_bytes_len == 0 {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestMissing);
        }
        if self.exact_request_bytes_len
            > u64::try_from(MAX_PROVIDER_REQUEST_BYTES_V2).unwrap_or(u64::MAX)
        {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestTooLarge);
        }
        if self.exact_token_count == 0 {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestDigestMismatch);
        }
        if let Some(bytes) = &self.exact_request_bytes
            && (u64::try_from(bytes.len()).unwrap_or(u64::MAX) != self.exact_request_bytes_len
                || Digest32::of_bytes(bytes) != self.provider_request_digest)
        {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestDigestMismatch);
        }
        if self.stage_digest != self.compute_digest() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::StageDigestMismatch);
        }
        Ok(())
    }

    pub(super) fn compute_digest(&self) -> Digest32 {
        let mut bytes = STAGE_DOMAIN.to_vec();
        push_id(&mut bytes, &self.dispatch_id);
        push_u64(&mut bytes, self.generation);
        for digest in [
            self.bundle_digest,
            self.canonical_serialization_proof_digest,
            self.canonical_payload_digest,
            self.attachment_digest,
            self.snapshot_successor_digest,
            self.preparation_digest,
            self.provider_request_digest,
            self.provider_request_coverage_digest,
            self.wire_semantic_digest,
            self.tokenizer_identity_digest,
            self.tokenizer_attestation_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        push_u64(&mut bytes, self.exact_token_count);
        push_u64(&mut bytes, self.exact_request_bytes_len);
        Digest32::of_bytes(&bytes)
    }
}

impl ProviderBoundPromptStageV2 {
    pub(super) fn same_metadata(&self, other: &Self) -> bool {
        self.dispatch_id == other.dispatch_id
            && self.generation == other.generation
            && self.bundle_digest == other.bundle_digest
            && self.canonical_serialization_proof_digest
                == other.canonical_serialization_proof_digest
            && self.canonical_payload_digest == other.canonical_payload_digest
            && self.attachment_digest == other.attachment_digest
            && self.snapshot_successor_digest == other.snapshot_successor_digest
            && self.preparation_digest == other.preparation_digest
            && self.provider_request_digest == other.provider_request_digest
            && self.provider_request_coverage_digest == other.provider_request_coverage_digest
            && self.wire_semantic_digest == other.wire_semantic_digest
            && self.tokenizer_identity_digest == other.tokenizer_identity_digest
            && self.tokenizer_attestation_digest == other.tokenizer_attestation_digest
            && self.exact_token_count == other.exact_token_count
            && self.exact_request_bytes_len == other.exact_request_bytes_len
            && self.stage_digest == other.stage_digest
    }
}

impl fmt::Debug for ProviderBoundPromptStageV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ProviderBoundPromptStageV2")
            .field("dispatch_id", &self.dispatch_id)
            .field("generation", &self.generation)
            .field("stage_digest", &self.stage_digest)
            .field("provider_request_digest", &self.provider_request_digest)
            .field("exact_request_bytes_len", &self.exact_request_bytes_len)
            .field("request_materialized", &self.exact_request_bytes.is_some())
            .finish()
    }
}

#[derive(Clone, Eq, PartialEq)]
pub struct ProviderBoundDispatchLeaseV2 {
    disposition: ProviderBoundDispatchDispositionV2,
    dispatch_id: StableId,
    generation: u64,
    attempt_id: StableId,
    stage_digest: Digest32,
    claim_digest: Digest32,
    provider_request_digest: Digest32,
    provider_request_coverage_digest: Digest32,
    wire_semantic_digest: Digest32,
    tokenizer_attestation_digest: Digest32,
    exact_request_bytes: Vec<u8>,
}

impl fmt::Debug for ProviderBoundDispatchLeaseV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ProviderBoundDispatchLeaseV2")
            .field("disposition", &self.disposition)
            .field("dispatch_id", &self.dispatch_id)
            .field("generation", &self.generation)
            .field("attempt_id", &self.attempt_id)
            .field("claim_digest", &self.claim_digest)
            .field("provider_request_digest", &self.provider_request_digest)
            .field("exact_request_bytes_len", &self.exact_request_bytes.len())
            .finish()
    }
}

impl ProviderBoundDispatchLeaseV2 {
    #[must_use]
    pub const fn disposition(&self) -> ProviderBoundDispatchDispositionV2 {
        self.disposition
    }

    #[must_use]
    pub const fn dispatch_id(&self) -> &StableId {
        &self.dispatch_id
    }

    #[must_use]
    pub const fn generation(&self) -> u64 {
        self.generation
    }

    #[must_use]
    pub const fn attempt_id(&self) -> &StableId {
        &self.attempt_id
    }

    #[must_use]
    pub const fn claim_digest(&self) -> Digest32 {
        self.claim_digest
    }

    #[must_use]
    pub const fn provider_request_digest(&self) -> Digest32 {
        self.provider_request_digest
    }

    #[must_use]
    pub const fn provider_request_coverage_digest(&self) -> Digest32 {
        self.provider_request_coverage_digest
    }

    #[must_use]
    pub const fn wire_semantic_digest(&self) -> Digest32 {
        self.wire_semantic_digest
    }

    #[must_use]
    pub const fn tokenizer_attestation_digest(&self) -> Digest32 {
        self.tokenizer_attestation_digest
    }

    #[must_use]
    pub fn exact_request_bytes(&self) -> &[u8] {
        &self.exact_request_bytes
    }

    pub(super) fn from_entry(
        entry: &ProviderBoundRuntimeEntryV2,
        disposition: ProviderBoundDispatchDispositionV2,
    ) -> Result<Self, AgentdProviderBoundPromptRuntimeErrorV2> {
        let claim = entry
            .dispatch
            .as_ref()
            .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::DispatchConflict)?;
        let lease = Self {
            disposition,
            dispatch_id: entry.stage.dispatch_id.clone(),
            generation: entry.stage.generation,
            attempt_id: claim.attempt_id.clone(),
            stage_digest: entry.stage.stage_digest,
            claim_digest: claim.claim_digest,
            provider_request_digest: entry.stage.provider_request_digest,
            provider_request_coverage_digest: entry.stage.provider_request_coverage_digest,
            wire_semantic_digest: entry.stage.wire_semantic_digest,
            tokenizer_attestation_digest: entry.stage.tokenizer_attestation_digest,
            exact_request_bytes: entry
                .stage
                .exact_request_bytes
                .clone()
                .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::RecompileRequired)?,
        };
        lease.validate()?;
        Ok(lease)
    }

    fn validate(&self) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
        if self.generation == 0
            || self.exact_request_bytes.is_empty()
            || self.exact_request_bytes.len() > MAX_PROVIDER_REQUEST_BYTES_V2
            || Digest32::of_bytes(&self.exact_request_bytes) != self.provider_request_digest
        {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestDigestMismatch);
        }
        for (name, digest) in [
            ("stage", self.stage_digest),
            ("claim", self.claim_digest),
            ("provider_request", self.provider_request_digest),
            (
                "provider_request_coverage",
                self.provider_request_coverage_digest,
            ),
            ("wire_semantic", self.wire_semantic_digest),
            ("tokenizer_attestation", self.tokenizer_attestation_digest),
        ] {
            ensure_digest(name, digest)?;
        }
        Ok(())
    }
}
