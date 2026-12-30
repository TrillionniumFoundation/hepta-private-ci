//! Read-only HCSNPD01 consumption through the existing signed artifact owner.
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
use codex_hepta_neuron::HcsnPenPhaseErrorV1;
use codex_hepta_neuron::HcsnPenPhaseV1;
use codex_hepta_neuron::HcsnPenPredictionV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::SharedTerminalCellError;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Fixed model family and execution semantics, separate from the tabular law.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnPenPhaseProfileV1 {
    pub schema: Digest32,
    pub runtime: Digest32,
    pub device: Digest32,
    pub objective: Digest32,
    pub compatibility: Digest32,
}

impl HcsnPenPhaseProfileV1 {
    pub fn native_scalar() -> Self {
        let pin = |name: &str| Digest32::of_bytes(name.as_bytes());
        Self {
            schema: pin("hepta.hcsn.pen-phase.v1.HCSNPD01.raw-u8-8x2.24-cells.10-logits"),
            runtime: pin(
                "hepta.hcsn.pen-phase.v1.scalar-f32.analytic-hit-reset.dt-0.2.threshold-0.5",
            ),
            device: pin("hepta.hcsn.pen-phase.v1.native-cpu.f32-fma-exp-ln"),
            objective: pin("hepta.hcsn.pen-phase.v1.pendigits-ten-class-logits"),
            compatibility: pin(
                "hepta.hcsn.pen-phase.v1.raw-coordinates-0-through-100.zero-initial-state",
            ),
        }
    }

    /// Commit the exact owner-issued Replay use, without copying Memory content.
    pub fn source_use_digest(
        source: &SharedExperienceUseV1,
    ) -> Result<Digest32, HcsnPenModelErrorV1> {
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = source.purpose()
        else {
            return Err(HcsnPenModelErrorV1::Binding("Replay purpose"));
        };
        let support = source.source_support_digest();
        let mut bytes = b"hepta.hcsn.pen-phase.source-use.v1\0".to_vec();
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
pub enum HcsnPenModelErrorV1 {
    #[error("HCSN Pen model binding: {0}")]
    Binding(&'static str),
    #[error("HCSN Pen manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("HCSN Pen artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("HCSN Pen artifact pin: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("HCSN Pen numeric payload: {0}")]
    Payload(#[from] HcsnPenPhaseErrorV1),
    #[error("HCSN Pen Replay source: {0}")]
    Source(#[from] SharedTerminalCellError),
}

/// Bounded numeric advice. It carries no dispatch, selection or effect authority.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnPenModelPredictionV1 {
    pub artifact_id: StableId,
    pub manifest_digest: Digest32,
    pub input_digest: Digest32,
    pub prediction: HcsnPenPredictionV1,
    pub authority: AuthorityPosture,
}

/// Registered, decoded model with a current Replay dependency. Any failed use
/// drops both decoded state and cached bytes; callers must explicitly reload.
pub struct PublishedHcsnPenPhaseModelV1 {
    state: Option<PenPhaseState>,
}

struct PenPhaseState {
    source: SharedExperienceUseV1,
    manifest: ValidatedArtifactManifestV2,
    model: HcsnPenPhaseV1,
    cache: RevalidatingCandidate,
    trust_digest: Digest32,
}

fn current_manifest(
    owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    now: u64,
) -> Result<(ValidatedArtifactManifestV2, VerifiedCurrentRegistryViewV1), HcsnPenModelErrorV1> {
    if !owner.status(now).ready {
        return Err(HcsnPenModelErrorV1::Binding("artifact owner unavailable"));
    }
    let validated = owner.withdrawal_registry().admit_manifest(manifest, now)?;
    Ok((validated, owner.current_registry_view(now)?))
}

fn revalidate_current_use(
    source: &SharedExperienceUseV1,
    owner: &LearningArtifactOwnerService,
    manifest: &ValidatedArtifactManifestV2,
    current: &VerifiedCurrentRegistryViewV1,
    now: u64,
) -> Result<(), HcsnPenModelErrorV1> {
    SharedTerminalClockV1::NativeMilliseconds.revalidate_source_time_window(source, now)?;
    if !owner.status(now).ready {
        return Err(HcsnPenModelErrorV1::Binding("artifact owner unavailable"));
    }
    owner.revalidate_current_registry_view(current, now)?;
    if owner
        .withdrawal_registry()
        .admit_manifest(manifest.manifest.clone(), now)?
        != *manifest
    {
        return Err(HcsnPenModelErrorV1::Binding("current manifest"));
    }
    Ok(())
}

impl PenPhaseState {
    fn current(
        &self,
        source: &SharedExperienceUseV1,
        owner: &LearningArtifactOwnerService,
        clock: &mut impl FnMut() -> Result<u64, SharedTerminalCellError>,
    ) -> Result<VerifiedCurrentRegistryViewV1, HcsnPenModelErrorV1> {
        if source != &self.source {
            return Err(HcsnPenModelErrorV1::Binding("Replay source use changed"));
        }
        let (manifest, current) =
            current_manifest(owner, self.manifest.manifest.clone(), clock()?)?;
        if manifest != self.manifest || current.trust_digest() != self.trust_digest {
            return Err(HcsnPenModelErrorV1::Binding("current manifest or trust"));
        }
        // CURRENT is actual owner I/O; its prior clock sample cannot extend a
        // Replay lease, manifest window or authenticated current-view lifetime.
        revalidate_current_use(source, owner, &manifest, &current, clock()?)?;
        Ok(current)
    }
}

impl AgentdSharedReplayHostV1 {
    /// Cold-load from independently opened files and this owner's signed CURRENT.
    /// The native clock is sampled after each Memory await. No training receipt
    /// is synthesized; a producer must already have published the exact manifest.
    pub async fn load_pen_phase(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: LearningArtifactManifestV2,
        policy_id: &Sha256Digest,
        snapshot: File,
        payload: File,
    ) -> Result<PublishedHcsnPenPhaseModelV1, HcsnPenModelErrorV1> {
        self.load_pen_phase_with_clock(owner, manifest, policy_id, snapshot, payload, || {
            SharedTerminalClockV1::NativeMilliseconds.now()
        })
        .await
    }

    pub(crate) async fn load_pen_phase_with_clock(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: LearningArtifactManifestV2,
        policy_id: &Sha256Digest,
        snapshot: File,
        payload: File,
        mut clock: impl FnMut() -> Result<u64, SharedTerminalCellError>,
    ) -> Result<PublishedHcsnPenPhaseModelV1, HcsnPenModelErrorV1> {
        let source = self.read_source(policy_id).await?;
        let (validated, current) = current_manifest(owner, manifest, clock()?)?;
        revalidate_current_use(&source, owner, &validated, &current, clock()?)?;
        let value = &validated.manifest;
        let profile = HcsnPenPhaseProfileV1::native_scalar();
        if value.kind != ArtifactKind::Model
            || value.provenance_mode != ProvenanceModeV1::DatasetDerived
            || value.encoded_size_bytes != 10_664
            // The compatibility registry represents one predecessor edge only.
            || value.predecessor_ids.len() > 1
            || value.schema_profile_digest != profile.schema
            || value.runtime_tuple_digest != profile.runtime
            || value.device_profile_digest != profile.device
            || value.objective_class_digest != profile.objective
            || value.compatibility_digest != profile.compatibility
            || !value.lineage_digests.contains(&HcsnPenPhaseProfileV1::source_use_digest(&source)?)
        {
            return Err(HcsnPenModelErrorV1::Binding(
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
            return Err(HcsnPenModelErrorV1::Binding("registered V2 manifest"));
        }
        let candidate = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest: pin,
            },
        )?;
        let model = HcsnPenPhaseV1::load(candidate.bytes(), value.bytes_digest)?;
        // Four little-endian f32 values are the model's two means and deviations.
        if value.normalization_digest != Digest32::of_bytes(&candidate.bytes()[8..24]) {
            return Err(HcsnPenModelErrorV1::Binding("normalization bytes"));
        }
        let trust_digest = current.trust_digest();
        let mut cache = RevalidatingCandidate::new(candidate);
        cache.with_current(current, |_| ())?;
        let mut state = PenPhaseState {
            source,
            manifest: validated,
            model,
            cache,
            trust_digest,
        };
        let source = self.read_source(policy_id).await?;
        let current = state.current(&source, owner, &mut clock)?;
        state.cache.with_current(current, |_| ())?;
        Ok(PublishedHcsnPenPhaseModelV1 { state: Some(state) })
    }

    /// Revalidate live source permission, dataset withdrawal, expiry, signed
    /// registry lineage and owner binding before running the actual 24 cells.
    pub async fn predict_pen_phase(
        &self,
        model: &mut PublishedHcsnPenPhaseModelV1,
        owner: &LearningArtifactOwnerService,
        points: &[u8; 16],
    ) -> Result<HcsnPenModelPredictionV1, HcsnPenModelErrorV1> {
        self.predict_pen_phase_with_clock(model, owner, points, || {
            SharedTerminalClockV1::NativeMilliseconds.now()
        })
        .await
    }

    pub(crate) async fn predict_pen_phase_with_clock(
        &self,
        model: &mut PublishedHcsnPenPhaseModelV1,
        owner: &LearningArtifactOwnerService,
        points: &[u8; 16],
        mut clock: impl FnMut() -> Result<u64, SharedTerminalCellError>,
    ) -> Result<HcsnPenModelPredictionV1, HcsnPenModelErrorV1> {
        let mut state = model
            .state
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let source = self.read_source(state.source.policy_id()).await?;
        let current = state.current(&source, owner, &mut clock)?;
        let prediction = state
            .cache
            .with_current(current, |_| state.model.predict(points))??;
        SharedTerminalClockV1::NativeMilliseconds
            .revalidate_source_time_window(&source, clock()?)?;
        let output = HcsnPenModelPredictionV1 {
            artifact_id: state.manifest.manifest.artifact_id.clone(),
            manifest_digest: state.manifest.manifest_digest,
            input_digest: Digest32::of_bytes(points),
            prediction,
            authority: AuthorityPosture::DENY_ALL,
        };
        model.state = Some(state);
        Ok(output)
    }
}
