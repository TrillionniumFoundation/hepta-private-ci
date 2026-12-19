//! Exact publication bindings for E's independent terminal critic.
//! These descriptors name bytes and provenance; they create no authority.

use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadPayloadErrorV1;
use codex_hepta_neuron::CellHeadPayloadPinV1;
use codex_hepta_neuron::MAX_CELL_HEAD_PAYLOAD_BYTES_V1;
use codex_hepta_neuron::MaskedHeadStatisticsV1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_types::Digest32;

use crate::AgentdIntuitionPolicyError;
use crate::DecisionReplayBindingErrorV1;
use crate::decision_replay_binding_payload_v1;
use super::CellTerminalHeadErrorV1;
use super::CellTerminalHeadFitAttemptV1;
use super::FrozenCellTerminalRowV1;
use super::cell_terminal_head_scope_v1;

#[path = "cell_terminal_head_publication_runtime.rs"]
mod runtime;
pub use runtime::LoadedCellTerminalHeadV1;

#[derive(Debug, thiserror::Error)]
pub enum CellTerminalHeadPublicationErrorV1 {
    #[error("terminal head publication binding: {0}")]
    Binding(&'static str),
    #[error("terminal source: {0}")]
    Terminal(#[from] CellTerminalHeadErrorV1),
    #[error("learning host: {0}")]
    Learning(#[from] AgentdIntuitionPolicyError),
    #[error("observed Replay source: {0}")]
    Source(#[from] crate::SharedTerminalCellError),
    #[error("Replay relation: {0}")]
    Relation(#[from] DecisionReplayBindingErrorV1),
    #[error("artifact owner: {0}")]
    Owner(#[from] artifacts::LearningArtifactOwnerServiceError),
    #[error("artifact manifest: {0}")]
    Manifest(#[from] artifacts::ArtifactClosureError),
    #[error("pinned artifact: {0}")]
    Pin(#[from] artifacts::PinnedCandidateLoadError),
    #[error("head payload: {0}")]
    Payload(#[from] CellHeadPayloadErrorV1),
    #[error("head evaluation: {0}")]
    Evaluation(#[from] CellHeadError),
    #[error("terminal head consumer is closed")]
    Closed,
    #[error("publication acknowledged, subsequent check failed: {source}")]
    AcknowledgedUnavailable {
        receipt: Box<artifacts::ArtifactPublicationReceiptV1>,
        source: Box<CellTerminalHeadPublicationErrorV1>,
    },
}
use CellTerminalHeadPublicationErrorV1 as Error;

/// Independently retained expectations, never a training or use grant. A cold
/// loader relies on the existing admission/registry trust for the recorded fit;
/// it does not rerun or independently prove that numerical execution occurred.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTerminalHeadPublicationBindingV1 {
    pub head_pin: CellHeadPayloadPinV1,
    pub payload_bytes: u64,
    pub dataset_digest: Digest32,
    pub objective_digest: Digest32,
    pub profile_digest: Digest32,
    pub normalization_digest: Digest32,
    pub source_closure_digest: Digest32,
    pub statistics_digest: Digest32,
    pub fit_digest: Digest32,
    pub prior_digest: Digest32,
}

/// Deterministic inputs for the existing publisher's manifest and signed head.
/// Publication recomputes this from the private E attempt before accepting bytes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTerminalPublicationDescriptorV1 {
    pub binding: CellTerminalHeadPublicationBindingV1,
    pub payload: Vec<u8>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTerminalHeadLoadSpecV1 {
    pub binding: CellTerminalHeadPublicationBindingV1,
    pub manifest: artifacts::ValidatedArtifactManifestV2,
    pub owner_trust_digest: Digest32,
    pub storage_binding: Digest32,
    pub withdrawal_scope_digest: Digest32,
}

/// Original durable ACK plus independent reload expectations. E's private row
/// and signatures still need their existing host retention and current re-read.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PublishedCellTerminalHeadV1 {
    pub receipt: artifacts::ArtifactPublicationReceiptV1,
    pub load_spec: CellTerminalHeadLoadSpecV1,
}

struct FrozenBinding {
    profile: Digest32,
    statistics: Digest32,
    source: Digest32,
}

fn frozen_binding(frozen: &FrozenCellTerminalRowV1) -> Result<FrozenBinding, Error> {
    if frozen.bindings.len() != 1 { return Err(Error::Binding("single Decision relation")); }
    let profile = Digest32::of_bytes(cell_terminal_head_scope_v1(&frozen.profile)?.as_bytes());
    let statistics = MaskedHeadStatisticsV1::from_rows(frozen.profile.contract.clone(),
        std::slice::from_ref(&frozen.row)).and_then(|value| value.digest())
        .map_err(CellTerminalHeadErrorV1::from)?;
    let mut bytes = b"hepta.agentd.cell-terminal.publication-source.v1\0".to_vec();
    for digest in [profile, statistics, frozen.dataset.snapshot.dataset_digest,
        frozen.row.sample_id, frozen.outcome.event_digest, frozen.outcome.chain_digest,
        frozen.cell_receipt.operation_digest, frozen.cell_receipt.semantic_request_digest,
        frozen.cell_receipt.checkpoint_after, frozen.cell_receipt.model_output_digest] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [frozen.source.policy_id().as_str(), frozen.source.source_support_digest().as_str()] {
        bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
        bytes.extend_from_slice(value.as_bytes());
    }
    bytes.extend_from_slice(&frozen.source.policy_revision().to_be_bytes());
    // Existing canonical payload includes the exact original Decision event,
    // dataset, consumer and Replay scope. No current clock/frozen_at is hashed.
    for signed in &frozen.bindings {
        for part in [decision_replay_binding_payload_v1(&signed.binding)?, signed.evidence.signing_bytes()] {
            bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
            bytes.extend_from_slice(&part);
        }
        bytes.extend_from_slice(&signed.evidence.signature);
    }
    Ok(FrozenBinding { profile, statistics, source: Digest32::of_bytes(&bytes) })
}

impl CellTerminalPublicationDescriptorV1 {
    pub fn from_attempt(attempt: &CellTerminalHeadFitAttemptV1) -> Result<Self, Error> {
        let fit = attempt.result().map_err(|_| Error::Binding("E fit is not usable"))?;
        let frozen = &attempt.frozen;
        let context = frozen_binding(frozen)?;
        if fit.authority.grants_any() || fit.statistics_digest != context.statistics {
            return Err(Error::Binding("original numerical fit"));
        }
        let head = &fit.candidate;
        let payload = encode_cell_head_payload_v1(head)?;
        let binding = CellTerminalHeadPublicationBindingV1 {
            head_pin: CellHeadPayloadPinV1 { payload_digest: Digest32::of_bytes(&payload),
                cell_id: head.cell_id().clone(), generation: head.generation(), encoder_digest: head.encoder_digest(),
                head_digest: head.head_digest(), input_width: head.input_width(), action_width: head.action_width() },
            payload_bytes: payload.len() as u64, dataset_digest: frozen.dataset.snapshot.dataset_digest,
            objective_digest: frozen.profile.contract.objective_digest, profile_digest: context.profile,
            normalization_digest: frozen.profile.contract.normalization_digest, source_closure_digest: context.source,
            statistics_digest: context.statistics, fit_digest: fit.fit_digest, prior_digest: frozen.profile.contract.prior_digest,
        };
        Ok(Self { binding, payload })
    }
}

impl CellTerminalHeadPublicationBindingV1 {
    pub fn schema_profile_digest() -> Digest32 {
        Digest32::of_bytes(b"hepta.agentd.cell-terminal.canonical-head-payload.v1")
    }

    pub fn lineage_digests(&self) -> Vec<Digest32> {
        let mut values = vec![self.head_pin.head_digest, self.fit_digest, self.statistics_digest,
            self.prior_digest, self.profile_digest, self.source_closure_digest];
        values.sort_unstable(); values.dedup(); values
    }

    fn require_frozen(&self, frozen: &FrozenCellTerminalRowV1) -> Result<(), Error> {
        let context = frozen_binding(frozen)?;
        let contract = &frozen.profile.contract;
        if self.dataset_digest != frozen.dataset.snapshot.dataset_digest
            || self.objective_digest != contract.objective_digest || self.prior_digest != contract.prior_digest
            || self.normalization_digest != contract.normalization_digest || self.profile_digest != context.profile
            || self.statistics_digest != context.statistics || self.source_closure_digest != context.source
            || self.head_pin.generation != contract.generation.next().map_err(|_| Error::Binding("critic generation"))?
            || self.head_pin.encoder_digest != contract.encoder_digest
            || self.head_pin.input_width != contract.feature_width || self.head_pin.action_width != contract.action_ids.len()
        { return Err(Error::Binding("frozen source and candidate pins")); }
        Ok(())
    }

    fn require_manifest(&self, validated: &artifacts::ValidatedArtifactManifestV2, now: u64) -> Result<(), Error> {
        if artifacts::validate_artifact_manifest_v2(validated.manifest.clone(), now)? != *validated {
            return Err(Error::Binding("complete V2 manifest"));
        }
        let value = &validated.manifest;
        if value.kind != artifacts::ArtifactKind::Parameters || value.provenance_mode != artifacts::ProvenanceModeV1::DatasetDerived
            || value.generation != self.head_pin.generation || value.source_dataset_digests != [self.dataset_digest]
            || value.bytes_digest != self.head_pin.payload_digest || value.encoded_size_bytes != self.payload_bytes
            || self.payload_bytes == 0 || self.payload_bytes > MAX_CELL_HEAD_PAYLOAD_BYTES_V1 as u64
            || value.objective_class_digest != self.objective_digest || value.compatibility_digest != self.profile_digest
            || value.normalization_digest != self.normalization_digest || value.schema_profile_digest != Self::schema_profile_digest()
            || value.lineage_digests != self.lineage_digests() || !value.predecessor_ids.is_empty() || value.rollback_predecessor.is_some()
        { return Err(Error::Binding("first head publication manifest")); }
        Ok(())
    }
}

impl CellTerminalHeadLoadSpecV1 {
    fn compatibility_manifest(&self) -> artifacts::ArtifactManifest {
        let value = &self.manifest.manifest;
        artifacts::ArtifactManifest { artifact_id: value.artifact_id.clone(), kind: value.kind, generation: value.generation,
            predecessor_id: None, content_digest: value.bytes_digest, objective_digest: value.objective_class_digest,
            support_digest: self.manifest.manifest_digest, producer_id: value.producer_id.clone(),
            compatibility_digest: value.compatibility_digest, encoded_size_bytes: value.encoded_size_bytes }
    }

    fn require_owner(&self, owner: &artifacts::LearningArtifactOwnerService, now: u64) -> Result<(), Error> {
        self.binding.require_manifest(&self.manifest, now)?;
        if self.owner_trust_digest.is_zero() || self.storage_binding.is_zero()
            || self.owner_trust_digest != owner.trust_digest()
            || owner.withdrawal_registry().scope_digest() != Some(self.withdrawal_scope_digest)
            || owner.withdrawal_registry().admit_manifest(self.manifest.manifest.clone(), now)? != self.manifest
        { return Err(Error::Binding("current artifact owner and dataset eligibility")); }
        Ok(())
    }

    fn require_view(&self, view: &artifacts::VerifiedCurrentRegistryViewV1) -> Result<(), Error> {
        if view.trust_digest() != self.owner_trust_digest || view.receipt().binding != self.storage_binding
            || view.registry().manifest(&self.manifest.manifest.artifact_id) != Some(&self.compatibility_manifest())
        { return Err(Error::Binding("current complete registry manifest")); }
        Ok(())
    }
}

