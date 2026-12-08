//! Read-only HCSNQ001 consumption through the existing signed artifact owner.
//! Replay grants and registered dataset provenance remain distinct: this loader
//! verifies their commitments, but does not attest training or authorize adoption.

use std::fs::File;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::hcsn_qvi;
use codex_hepta_neuron::hcsn_qvi::Error as HcsnQviPayloadErrorV1;
use codex_hepta_neuron::hcsn_qvi::MODEL_BYTES;
use codex_hepta_neuron::hcsn_qvi::Model as HcsnQviModelV1;
use codex_hepta_neuron::hcsn_qvi::Output as HcsnQviOutputV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::SharedTerminalCellError;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Fixed model family and execution semantics, separate from the tabular law.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnQviProfileV1 {
    pub schema: Digest32,
    pub runtime: Digest32,
    pub device: Digest32,
    pub objective: Digest32,
    pub compatibility: Digest32,
}

impl HcsnQviProfileV1 {
    pub fn native_scalar() -> Self {
        let pin = |name: &str| Digest32::of_bytes(name.as_bytes());
        Self {
            schema: pin(hcsn_qvi::SCHEMA_PROFILE),
            runtime: pin(hcsn_qvi::RUNTIME_PROFILE),
            device: pin(hcsn_qvi::DEVICE_PROFILE),
            objective: pin(hcsn_qvi::OBJECTIVE_PROFILE),
            compatibility: pin(hcsn_qvi::COMPATIBILITY_PROFILE),
        }
    }

    /// Commit the exact owner-issued Replay use, without copying Memory content.
    pub fn source_use_digest(
        source: &SharedExperienceUseV1,
    ) -> Result<Digest32, HcsnQviModelErrorV1> {
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = source.purpose()
        else {
            return Err(HcsnQviModelErrorV1::Binding("Replay purpose"));
        };
        let support = source.source_support_digest();
        let mut bytes = b"hepta.hcsn.qvi.source-use.v1\0".to_vec();
        for part in [
            source.owner_id().as_str(),
            source.policy_id().as_str(),
            support.as_str(),
            source.consumer().agent_id().as_str(),
            source.consumer().workspace_sha256().as_str(),
            parameter_scope.as_str(),
            artifact_consumer.as_str(),
        ] {
            bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
            bytes.extend_from_slice(part.as_bytes());
        }
        bytes.extend_from_slice(&source.policy_revision().to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[derive(Debug, thiserror::Error)]
pub enum HcsnQviModelErrorV1 {
    #[error("HCSN QVI model binding: {0}")]
    Binding(&'static str),
    #[error("HCSN QVI manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("HCSN QVI artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("HCSN QVI artifact pin: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("HCSN QVI numeric payload: {0}")]
    Payload(#[from] HcsnQviPayloadErrorV1),
    #[error("HCSN QVI Replay source: {0}")]
    Source(#[from] SharedTerminalCellError),
}

/// Bounded numeric advice. It carries no dispatch, selection or effect authority.
#[derive(Clone, Debug)]
pub struct HcsnQviModelPredictionV1 {
    pub artifact_id: StableId,
    pub manifest_digest: Digest32,
    pub input_digest: Digest32,
    pub prediction: HcsnQviOutputV1,
    pub authority: AuthorityPosture,
}

/// Registered, decoded model with a current Replay dependency. Any failed use
/// drops both decoded state and cached bytes; callers must explicitly reload.
pub struct PublishedHcsnQviModelV1 {
    state: Option<QviState>,
}

struct QviState {
    source: SharedExperienceUseV1,
    manifest: ValidatedArtifactManifestV2,
    model: HcsnQviModelV1,
    cache: RevalidatingCandidate,
    trust_digest: Digest32,
}

fn current_manifest(
    owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    now: u64,
) -> Result<(ValidatedArtifactManifestV2, VerifiedCurrentRegistryViewV1), HcsnQviModelErrorV1> {
    if !owner.status(now).ready {
        return Err(HcsnQviModelErrorV1::Binding("artifact owner unavailable"));
    }
    let validated = owner.withdrawal_registry().admit_manifest(manifest, now)?;
    Ok((validated, owner.current_registry_view(now)?))
}

impl QviState {
    fn current(
        &self,
        source: &SharedExperienceUseV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<VerifiedCurrentRegistryViewV1, HcsnQviModelErrorV1> {
        if source != &self.source {
            return Err(HcsnQviModelErrorV1::Binding("Replay source use changed"));
        }
        let (manifest, current) = current_manifest(owner, self.manifest.manifest.clone(), now)?;
        if manifest != self.manifest || current.trust_digest() != self.trust_digest {
            return Err(HcsnQviModelErrorV1::Binding("current manifest or trust"));
        }
        Ok(current)
    }
}

impl AgentdSharedReplayHostV1 {
    /// Cold-load from independently opened files and this owner's signed CURRENT.
    /// The native clock is sampled after each Memory await. No training receipt
    /// is synthesized; a producer must already have published the exact manifest.
    pub async fn load_qvi(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: LearningArtifactManifestV2,
        policy_id: &Sha256Digest,
        snapshot: File,
        payload: File,
    ) -> Result<PublishedHcsnQviModelV1, HcsnQviModelErrorV1> {
        let source = self.read_source(policy_id).await?;
        let clock = SharedTerminalClockV1::NativeMilliseconds;
        let (validated, current) = current_manifest(owner, manifest, clock.now()?)?;
        let value = &validated.manifest;
        let profile = HcsnQviProfileV1::native_scalar();
        if value.kind != ArtifactKind::Model
            || value.provenance_mode != ProvenanceModeV1::DatasetDerived
            || value.encoded_size_bytes != MODEL_BYTES as u64
            // The compatibility registry represents one predecessor edge only.
            || value.predecessor_ids.len() > 1
            || value.schema_profile_digest != profile.schema
            || value.runtime_tuple_digest != profile.runtime
            || value.device_profile_digest != profile.device
            || value.objective_class_digest != profile.objective
            || value.compatibility_digest != profile.compatibility
            || !value.lineage_digests.contains(&HcsnQviProfileV1::source_use_digest(&source)?)
        {
            return Err(HcsnQviModelErrorV1::Binding(
                "model family or source lineage",
            ));
        }
        let pin = ArtifactManifest {
            artifact_id: value.artifact_id.clone(),
            kind: value.kind,
            generation: value.generation,
            predecessor_id: if value.predecessor_ids.len() == 1 {
                value.predecessor_ids.first().cloned()
            } else {
                None
            },
            content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest,
            support_digest: validated.manifest_digest,
            producer_id: value.producer_id.clone(),
            compatibility_digest: value.compatibility_digest,
            encoded_size_bytes: value.encoded_size_bytes,
        };
        if current.registry().manifest(&pin.artifact_id) != Some(&pin) {
            return Err(HcsnQviModelErrorV1::Binding("registered V2 manifest"));
        }
        let candidate = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest: pin,
            },
        )?;
        if Digest32::of_bytes(candidate.bytes()) != value.bytes_digest {
            return Err(HcsnQviModelErrorV1::Binding("QVI payload identity"));
        }
        let model = HcsnQviModelV1::decode(candidate.bytes())?;
        // Inputs are already normalized five-feature sequences. This family
        // declares that contract explicitly; it never reuses PD01 statistics.
        if value.normalization_digest
            != Digest32::of_bytes(hcsn_qvi::NORMALIZATION_PROFILE.as_bytes())
        {
            return Err(HcsnQviModelErrorV1::Binding(
                "QVI input normalization contract",
            ));
        }
        let trust_digest = current.trust_digest();
        let mut cache = RevalidatingCandidate::new(candidate);
        cache.with_current(current, |_| ())?;
        let mut state = QviState {
            source,
            manifest: validated,
            model,
            cache,
            trust_digest,
        };
        let source = self.read_source(policy_id).await?;
        let current = state.current(&source, owner, clock.now()?)?;
        state.cache.with_current(current, |_| ())?;
        Ok(PublishedHcsnQviModelV1 { state: Some(state) })
    }

    /// Revalidate live source permission, dataset withdrawal, expiry, signed
    /// registry lineage and owner binding before running the actual 8 cells and complete 40+8+1 probability laws.
    pub async fn predict_qvi(
        &self,
        model: &mut PublishedHcsnQviModelV1,
        owner: &LearningArtifactOwnerService,
        sequence: &[[f64; 5]],
    ) -> Result<HcsnQviModelPredictionV1, HcsnQviModelErrorV1> {
        let mut state = model
            .state
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let source = self.read_source(state.source.policy_id()).await?;
        let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
        let current = state.current(&source, owner, now)?;
        let prediction = state.cache.with_current(current, |_| {
            state.model.forward(sequence, hcsn_qvi::TraceMode::Omit)
        })??;
        let output = HcsnQviModelPredictionV1 {
            artifact_id: state.manifest.manifest.artifact_id.clone(),
            manifest_digest: state.manifest.manifest_digest,
            input_digest: qvi_input_digest(sequence),
            prediction,
            authority: AuthorityPosture::DENY_ALL,
        };
        model.state = Some(state);
        Ok(output)
    }
}

/// Order- and shape-bound input identity; finite/bounded validation is performed
/// by the typed model before any output is returned.
fn qvi_input_digest(sequence: &[[f64; 5]]) -> Digest32 {
    let mut bytes = b"hepta.hcsn.qvi.input.v1\0".to_vec();
    bytes.extend_from_slice(&(sequence.len() as u64).to_be_bytes());
    for frame in sequence {
        for value in frame {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
    }
    Digest32::of_bytes(&bytes)
}
