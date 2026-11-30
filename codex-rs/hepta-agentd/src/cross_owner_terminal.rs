//! Explicit cross-consumer reuse of an immutable, owner-published terminal cell.
//!
//! Training provenance remains bound to A. A separate, current Replay grant for
//! B and independently verified evaluation/selection are required. This adapter
//! issues no grant, signature, trust, model-effect or FinalUse authority.

use std::sync::Arc;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence_eval::ProductQualificationReceiptV1;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalPublicationErrorV1;
use crate::SignedDecisionReplayBindingV1;

#[path = "cross_owner_terminal_validation.rs"]
mod validation;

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

/// Receiver policy supplied by the trusted host composition, never by an
/// untrusted reuse request. It pins B's existing consumer and independently
/// activated learning authority; constructing it grants no role or source use.
#[derive(Clone)]
pub struct CrossOwnerTerminalRecipientPolicyV1 {
    consumer: FederationConsumerAccess,
    selector_id: StableId,
    evaluation_owner: Arc<IntuitionPolicyLearningSink>,
}

impl CrossOwnerTerminalRecipientPolicyV1 {
    pub fn new(
        consumer: FederationConsumerAccess,
        selector_id: StableId,
        evaluation_owner: Arc<IntuitionPolicyLearningSink>,
    ) -> Self {
        Self {
            consumer,
            selector_id,
            evaluation_owner,
        }
    }
}

/// Original opaque candidate and receipts, retained in full for every reuse
/// check. The evaluation dataset may differ from the immutable training dataset.
#[derive(Clone, Debug)]
pub struct CrossOwnerTerminalReuseRequestV1 {
    pub candidate: SharedTerminalCandidateV1,
    pub training_source: SharedExperienceUseV1,
    pub training_dataset: DatasetSnapshotReceiptV3,
    pub evaluation_dataset: DatasetSnapshotReceiptV3,
    pub training_source_bindings: Vec<SignedDecisionReplayBindingV1>,
    pub original_publication: LearningArtifactPublishRequestV1,
    pub qualification: ProductQualificationReceiptV1,
    pub selection: VerifiedSelfEvolutionSelectionV1,
    pub relation: SignedCrossOwnerTerminalReuseV1,
}

/// Read-only admission, not an effect capability. Revalidation uses the same
/// original training receipt and the exact recipient grant revision.
pub struct PreparedCrossOwnerTerminalReuseV1 {
    request: CrossOwnerTerminalReuseRequestV1,
    recipient_source: SharedExperienceUseV1,
    recipient_policy: CrossOwnerTerminalRecipientPolicyV1,
    recipient_host: Arc<AgentdSharedReplayHostV1>,
    training_owner: Arc<IntuitionPolicyLearningSink>,
    publication: ArtifactPublicationReceiptV1,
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

impl AgentdSharedReplayHostV1 {
    /// Explicit host-composition entry. The existing Replay host authenticates
    /// B's consumer/workspace. The caller supplies its sole production sink and
    /// artifact owner; this entry creates neither another writer nor authority.
    pub async fn prepare_cross_owner_terminal_reuse(
        self: &Arc<Self>,
        recipient_policy_id: &Sha256Digest,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
        request: CrossOwnerTerminalReuseRequestV1,
    ) -> Result<PreparedCrossOwnerTerminalReuseV1, CrossOwnerTerminalReuseErrorV1> {
        let recipient_source = self.read_source(recipient_policy_id).await?;
        let publication = with_owners(
            learning,
            recipient_policy,
            |training, evaluation, ms, us| {
                validation::validate(
                    &request,
                    &recipient_source,
                    recipient_policy,
                    training,
                    evaluation,
                    owner,
                    ms,
                    us,
                    || Ok(()),
                )
                .map(|(receipt, _)| receipt)
            },
        )?;
        Ok(PreparedCrossOwnerTerminalReuseV1 {
            request,
            recipient_source,
            recipient_policy: recipient_policy.clone(),
            recipient_host: Arc::clone(self),
            training_owner: Arc::clone(learning),
            publication,
        })
    }
}

impl PreparedCrossOwnerTerminalReuseV1 {
    pub fn binding(&self) -> &CrossOwnerTerminalReuseBindingV1 {
        &self.request.relation.binding
    }

    pub fn publication_receipt(&self) -> &ArtifactPublicationReceiptV1 {
        &self.publication
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub(crate) async fn with_current_admission<T>(
        &self,
        host: &Arc<AgentdSharedReplayHostV1>,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
        admission: &(impl Fn() -> Result<(), CrossOwnerTerminalReuseErrorV1> + Sync),
        consume: impl FnOnce(VerifiedCurrentRegistryViewV1) -> Result<T, CrossOwnerTerminalReuseErrorV1>,
    ) -> Result<T, CrossOwnerTerminalReuseErrorV1> {
        if !Arc::ptr_eq(host, &self.recipient_host)
            || !Arc::ptr_eq(learning, &self.training_owner)
            || recipient_policy.consumer != self.recipient_policy.consumer
            || recipient_policy.selector_id != self.recipient_policy.selector_id
            || !Arc::ptr_eq(
                &recipient_policy.evaluation_owner,
                &self.recipient_policy.evaluation_owner,
            )
        {
            return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                "recipient authority changed",
            ));
        }
        let recipient = host.read_source(self.recipient_source.policy_id()).await?;
        if recipient != self.recipient_source {
            return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                "recipient grant changed",
            ));
        }
        with_owners(
            learning,
            recipient_policy,
            |training, evaluation, ms, us| {
                let (publication, current) = validation::validate(
                    &self.request,
                    &recipient,
                    recipient_policy,
                    training,
                    evaluation,
                    owner,
                    ms,
                    us,
                    admission,
                )?;
                if publication != self.publication {
                    return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                        "publication changed",
                    ));
                }
                // No writer guard crosses the Memory await above. The bounded
                // read-only consumer remains within these two owner writer locks.
                consume(current)
            },
        )
    }
}

// Two existing owners, each with one writer. All Memory I/O precedes this
// synchronous boundary. A process-stable total lock order prevents A→B/B→A
// deadlock, and clocks are sampled only after both locks have been acquired.
fn with_owners<T>(
    training: &Arc<IntuitionPolicyLearningSink>,
    recipient: &CrossOwnerTerminalRecipientPolicyV1,
    operation: impl FnOnce(
        &codex_hepta_learning_ledger::LedgerWriter,
        &codex_hepta_learning_ledger::LedgerWriter,
        u64,
        u64,
    ) -> Result<T, CrossOwnerTerminalReuseErrorV1>,
) -> Result<T, CrossOwnerTerminalReuseErrorV1> {
    let evaluation = &recipient.evaluation_owner;
    if Arc::ptr_eq(training, evaluation) {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "distinct time-domain owners",
        ));
    }
    let run = |training: &codex_hepta_learning_ledger::LedgerWriter,
               evaluation: &codex_hepta_learning_ledger::LedgerWriter| {
        let (ms, us) = now_pair()?;
        operation(training, evaluation, ms, us)
    };
    let lock_error = |_| CrossOwnerTerminalReuseErrorV1::Binding("learning owner lock");
    if Arc::as_ptr(training).addr() < Arc::as_ptr(evaluation).addr() {
        training
            .with_writer(|a| evaluation.with_writer(|b| run(a, b)).map_err(lock_error)?)
            .map_err(lock_error)?
    } else {
        evaluation
            .with_writer(|b| training.with_writer(|a| run(a, b)).map_err(lock_error)?)
            .map_err(lock_error)?
    }
}

// One real clock sample, preserving the evaluation owner's microsecond domain.
// Flooring milliseconds and multiplying back would discard valid sub-ms time.
pub(super) fn now_pair() -> Result<(u64, u64), CrossOwnerTerminalReuseErrorV1> {
    let elapsed = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("host clock before epoch"))?;
    let micros = u64::try_from(elapsed.as_micros())
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("host clock overflow"))?;
    Ok((micros / 1_000, micros))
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

#[path = "cross_owner_terminal_preview.rs"]
mod preview;

pub use preview::CrossOwnerTerminalPreviewV1;

#[cfg(test)]
#[path = "cross_owner_terminal_tests.rs"]
mod tests;
