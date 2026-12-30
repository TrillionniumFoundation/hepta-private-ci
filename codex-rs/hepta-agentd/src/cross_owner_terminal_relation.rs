//! Canonical cross-owner signing material only.
//!
//! These values identify the immutable training provenance and the separate
//! recipient evidence. They perform no live admission, grant creation, signature
//! verification, model loading, selection consumption or FinalUse authorization.

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_intelligence_eval::ProductQualificationReceiptV1;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalPublicationErrorV1;

/// Exact material for the existing producer, evaluator and recipient's selector
/// to sign. Constructing this value confers no permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CrossOwnerTerminalReuseBindingV1 {
    pub reuse_id: StableId,
    pub artifact_digest: Digest32,
    pub payload_digest: Digest32,
    pub training_dataset_digest: Digest32,
    pub training_source_use_digest: Digest32,
    pub recipient_source_use_digest: Digest32,
    pub manifest_digest: Digest32,
    pub publication_digest: Digest32,
    pub artifact_storage_binding: Digest32,
    pub artifact_trust_digest: Digest32,
    pub recipient_trust_digest: Digest32,
    pub qualification_digest: Digest32,
    pub selection_digest: Digest32,
    pub final_use_binding: FinalUseBinding,
}

/// Signatures under the already activated learning verifier. None is a Memory
/// grant or a FinalUse token. A recipient still needs its own current grant.
#[derive(Clone, Debug)]
pub struct SignedCrossOwnerTerminalReuseV1 {
    pub binding: CrossOwnerTerminalReuseBindingV1,
    pub producer: SignedLearningEvidenceV1,
    pub recipient_producer: SignedLearningEvidenceV1,
    pub evaluator: SignedLearningEvidenceV1,
    pub selector: SignedLearningEvidenceV1,
}

#[derive(Debug, thiserror::Error)]
pub enum CrossOwnerTerminalReuseErrorV1 {
    #[error("cross-owner terminal binding: {0}")]
    Binding(&'static str),
    #[error("cross-owner terminal source: {0}")]
    Source(#[from] SharedTerminalCellError),
    #[error("cross-owner terminal publication: {0}")]
    Publication(#[from] SharedTerminalPublicationErrorV1),
    #[error("cross-owner terminal evidence: {0}")]
    Evidence(#[from] codex_hepta_learning_ledger::SignedEvidenceError),
    #[error("cross-owner terminal source relation: {0}")]
    Relation(#[from] crate::DecisionReplayBindingErrorV1),
    #[error("cross-owner terminal ledger: {0}")]
    Ledger(#[from] codex_hepta_learning_ledger::ProductionLedgerError),
    #[error("cross-owner terminal owner: {0}")]
    Owner(#[from] codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError),
    #[error("cross-owner terminal manifest: {0}")]
    Manifest(#[from] codex_hepta_learning_artifacts::ArtifactClosureError),
    #[error("cross-owner terminal pin: {0}")]
    Pin(#[from] codex_hepta_learning_artifacts::PinnedCandidateLoadError),
    #[error("cross-owner terminal final use: {0}")]
    FinalUse(#[from] codex_hepta_contracts::FinalUseError),
    #[error("cross-owner terminal payload: {0}")]
    Payload(#[from] codex_hepta_bellman_operator::TabularPayloadError),
}

/// Canonical relation bytes. Exact consumer/workspace/purpose are committed by
/// recipient_source_use_digest, which is recomputed from an owner-read grant.
pub fn cross_owner_terminal_reuse_payload_v1(
    binding: &CrossOwnerTerminalReuseBindingV1,
) -> Result<Vec<u8>, CrossOwnerTerminalReuseErrorV1> {
    let digests = [
        binding.artifact_digest,
        binding.payload_digest,
        binding.training_dataset_digest,
        binding.training_source_use_digest,
        binding.recipient_source_use_digest,
        binding.manifest_digest,
        binding.publication_digest,
        binding.artifact_storage_binding,
        binding.artifact_trust_digest,
        binding.recipient_trust_digest,
        binding.qualification_digest,
        binding.selection_digest,
    ];
    let final_use = &binding.final_use_binding;
    if digests.iter().copied().any(Digest32::is_zero)
        || final_use.subject_id.is_empty()
        || final_use.destination_id.is_empty()
        || final_use.subject_id.len() > 512
        || final_use.destination_id.len() > 512
        || final_use.subject_id.as_bytes().contains(&0)
        || final_use.destination_id.as_bytes().contains(&0)
        || final_use.request_sha256 == [0; 32]
        || final_use.scope_sha256 == [0; 32]
        || final_use.payload_sha256 == [0; 32]
    {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding("relation fields"));
    }
    let mut bytes = b"hepta.agentd.cross-owner-terminal-reuse.v1\0".to_vec();
    for value in [
        binding.reuse_id.as_str(),
        final_use.subject_id.as_str(),
        final_use.destination_id.as_str(),
    ] {
        bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
        bytes.extend_from_slice(value.as_bytes());
    }
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&final_use.request_sha256);
    bytes.extend_from_slice(&final_use.scope_sha256);
    bytes.extend_from_slice(&final_use.payload_sha256);
    Ok(bytes)
}

impl CrossOwnerTerminalReuseBindingV1 {
    /// Derive signing material from supplied evidence. Admission separately
    /// verifies all owners, live grants, full provenance and independent actors.
    #[allow(clippy::too_many_arguments)]
    pub fn for_candidate(
        reuse_id: StableId,
        candidate: &SharedTerminalCandidateV1,
        recipient_source: &SharedExperienceUseV1,
        publication_request: &LearningArtifactPublishRequestV1,
        publication: &ArtifactPublicationReceiptV1,
        artifact_trust_digest: Digest32,
        recipient_trust_digest: Digest32,
        qualification: &ProductQualificationReceiptV1,
        selection: &VerifiedSelfEvolutionSelectionV1,
        final_use_binding: FinalUseBinding,
    ) -> Result<Self, CrossOwnerTerminalReuseErrorV1> {
        let manifest = &publication_request.admission.validated_manifest;
        let binding = Self {
            reuse_id,
            artifact_digest: candidate.artifact().artifact_digest,
            payload_digest: manifest.manifest.bytes_digest,
            training_dataset_digest: candidate.artifact().dataset_digest,
            training_source_use_digest: candidate.source_use_digest(),
            recipient_source_use_digest: replay_use_digest(recipient_source),
            manifest_digest: manifest.manifest_digest,
            publication_digest: publication_digest(publication),
            artifact_storage_binding: publication_request.signed_current_head.binding,
            artifact_trust_digest,
            recipient_trust_digest,
            qualification_digest: qualification.evidence_digest,
            selection_digest: selection.selection_digest(),
            final_use_binding,
        };
        cross_owner_terminal_reuse_payload_v1(&binding)?;
        Ok(binding)
    }
}

pub(super) fn replay_use_digest(source: &SharedExperienceUseV1) -> Digest32 {
    let mut bytes = b"hepta.shared-terminal.source-use.v1\0".to_vec();
    bytes.extend_from_slice(source.policy_id().as_str().as_bytes());
    bytes.extend_from_slice(&source.policy_revision().to_be_bytes());
    bytes.extend_from_slice(source.source_support_digest().as_str().as_bytes());
    Digest32::of_bytes(&bytes)
}

fn publication_digest(receipt: &ArtifactPublicationReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.agentd.cross-owner-publication.v1\0".to_vec();
    bytes.extend_from_slice(&(receipt.operation_id.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(receipt.operation_id.as_str().as_bytes());
    for digest in [
        receipt.admission_digest,
        receipt.registry_head_digest,
        receipt.witness_digest,
        receipt.state_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&receipt.acknowledged_at.to_be_bytes());
    bytes.push(u8::from(receipt.authority.grants_any()));
    Digest32::of_bytes(&bytes)
}
