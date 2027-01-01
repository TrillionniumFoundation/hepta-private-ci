//! DatasetIndependent stopping-head consumption through the existing artifact
//! owner. Publication, read-only consumption and task adoption remain distinct.

use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::HcsnThreeStepErrorV1;
use codex_hepta_neuron::HcsnThreeStepPredictionV1;
use codex_hepta_neuron::HcsnThreeStepStoppingHeadV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::fs::File;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnThreeStepProfileV1 {
    pub schema: Digest32,
    pub runtime: Digest32,
    pub device: Digest32,
    pub objective: Digest32,
    pub compatibility: Digest32,
    pub normalization: Digest32,
    pub authoring_code: Digest32,
    pub theory: Digest32,
}

impl HcsnThreeStepProfileV1 {
    pub fn native_exact(
        head: &HcsnThreeStepStoppingHeadV1,
    ) -> Result<Self, HcsnThreeStepModelErrorV1> {
        let pin = |text: &str| Digest32::of_bytes(text.as_bytes());
        let source = |text: &str| {
            text.parse()
                .map_err(|_| HcsnThreeStepModelErrorV1::Binding("compiled source identity"))
        };
        Ok(Self {
            schema: pin("hepta.hcsn-three-step-stopping-head.v1"),
            runtime: pin(
                "hepta.hcsn-three-step-stopping.v1.rust-u128-exact-rational.clocked-state-query.observation-count-not-wall-clock",
            ),
            device: pin("hepta.hcsn-three-step-stopping.v1.native-cpu.integer-no-floating-point"),
            objective: head.objective_digest(),
            compatibility: head.domain_digest(),
            normalization: pin(
                "hepta.hcsn-three-step-stopping.v1.clocked-state-index-0-through-7.no-normalization",
            ),
            authoring_code: source(
                "11598b2da27ab2329a654dcd70fddbedffc7ca3e50f06887333edc64cef0c375",
            )?,
            theory: source("f141587f0ad011057cedc5ab995d00dc2f296f6ff1e47452a659066b078f0a41")?,
        })
    }
}

#[derive(Debug, thiserror::Error)]
pub enum HcsnThreeStepModelErrorV1 {
    #[error("HCSN three-step binding: {0}")]
    Binding(&'static str),
    #[error("HCSN three-step manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("HCSN three-step artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("HCSN three-step artifact pin: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("HCSN three-step numerical parameters: {0}")]
    Parameters(#[from] HcsnThreeStepErrorV1),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnThreeStepModelPredictionV1 {
    pub artifact_id: StableId,
    pub manifest_digest: Digest32,
    pub input_digest: Digest32,
    pub validated_at_ms: u64,
    pub prediction: HcsnThreeStepPredictionV1,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnStoppingComparisonV1 {
    pub candidate: crate::HcsnLatticeModelPredictionV1,
    pub baseline: HcsnThreeStepModelPredictionV1,
    pub objective_digest: Digest32,
    pub difference: [i64; 2],
    pub authority: AuthorityPosture,
}

pub struct PublishedHcsnThreeStepModelV1 {
    state: Option<ModelState>,
}
struct ModelState {
    manifest: ValidatedArtifactManifestV2,
    head: HcsnThreeStepStoppingHeadV1,
    cache: RevalidatingCandidate,
    trust_digest: Digest32,
    last_validated_at: u64,
}

fn current(
    owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    now: u64,
) -> Result<(ValidatedArtifactManifestV2, VerifiedCurrentRegistryViewV1), HcsnThreeStepModelErrorV1>
{
    if !owner.status(now).ready {
        return Err(HcsnThreeStepModelErrorV1::Binding("owner unavailable"));
    }
    let validated = owner.withdrawal_registry().admit_manifest(manifest, now)?;
    let view = owner.current_registry_view(now)?;
    owner.revalidate_current_registry_view(&view, now)?;
    Ok((validated, view))
}

impl PublishedHcsnThreeStepModelV1 {
    pub(crate) fn objective_digest(&self) -> Result<Digest32, HcsnThreeStepModelErrorV1> {
        self.state
            .as_ref()
            .map(|state| state.head.objective_digest())
            .ok_or_else(|| PinnedCandidateLoadError::Unavailable.into())
    }

    pub(crate) fn load(
        owner: &LearningArtifactOwnerService,
        manifest: LearningArtifactManifestV2,
        snapshot: File,
        payload: File,
        now: u64,
    ) -> Result<Self, HcsnThreeStepModelErrorV1> {
        let (validated, view) = current(owner, manifest, now)?;
        let m = &validated.manifest;
        if !matches!(m.kind, ArtifactKind::Model | ArtifactKind::Parameters)
            || m.provenance_mode != ProvenanceModeV1::DatasetIndependent
            || !m.source_dataset_digests.is_empty()
            || m.predecessor_ids.len() > 1
            || m.encoded_size_bytes > 16_384
        {
            return Err(HcsnThreeStepModelErrorV1::Binding(
                "independent model or parameters family",
            ));
        }
        let pin = ArtifactManifest {
            artifact_id: m.artifact_id.clone(),
            kind: m.kind,
            generation: m.generation,
            predecessor_id: m.predecessor_ids.first().cloned(),
            content_digest: m.bytes_digest,
            objective_digest: m.objective_class_digest,
            support_digest: validated.manifest_digest,
            producer_id: m.producer_id.clone(),
            compatibility_digest: m.compatibility_digest,
            encoded_size_bytes: m.encoded_size_bytes,
        };
        if view.registry().manifest(&pin.artifact_id) != Some(&pin) {
            return Err(HcsnThreeStepModelErrorV1::Binding(
                "registered complete manifest",
            ));
        }
        let candidate = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: view.receipt(),
                manifest: pin,
            },
        )?;
        let head = HcsnThreeStepStoppingHeadV1::load(candidate.bytes(), m.bytes_digest)?;
        let p = HcsnThreeStepProfileV1::native_exact(&head)?;
        if m.schema_profile_digest != p.schema
            || m.runtime_tuple_digest != p.runtime
            || m.device_profile_digest != p.device
            || m.objective_class_digest != p.objective
            || m.compatibility_digest != p.compatibility
            || m.normalization_digest != p.normalization
            || m.training_code_digest != p.authoring_code
            || !m.lineage_digests.contains(&p.authoring_code)
            || !m.lineage_digests.contains(&p.theory)
        {
            return Err(HcsnThreeStepModelErrorV1::Binding(
                "complete numerical or authoring profile",
            ));
        }
        let trust_digest = view.trust_digest();
        let mut cache = RevalidatingCandidate::new(candidate);
        cache.with_current(view, |_| ())?;
        Ok(Self {
            state: Some(ModelState {
                manifest: validated,
                head,
                cache,
                trust_digest,
                last_validated_at: now,
            }),
        })
    }

    /// Every use samples the owner clock again. A stale/changed owner, expiry,
    /// rollback or invalid state destroys both the resident head and its bytes.
    pub(crate) fn predict(
        &mut self,
        owner: &LearningArtifactOwnerService,
        state: u8,
        now: u64,
    ) -> Result<HcsnThreeStepModelPredictionV1, HcsnThreeStepModelErrorV1> {
        let mut model = self
            .state
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        if now < model.last_validated_at {
            return Err(HcsnThreeStepModelErrorV1::Binding("clock rollback"));
        }
        let (manifest, view) = current(owner, model.manifest.manifest.clone(), now)?;
        if manifest != model.manifest || view.trust_digest() != model.trust_digest {
            return Err(HcsnThreeStepModelErrorV1::Binding(
                "manifest or owner trust changed",
            ));
        }
        let prediction = model
            .cache
            .with_current(view, |_| model.head.query(state))??;
        let mut input = b"hepta.hcsn-three-step.query.v1\0".to_vec();
        input.extend_from_slice(prediction.head_digest.as_array());
        input.push(state);
        let output = HcsnThreeStepModelPredictionV1 {
            artifact_id: model.manifest.manifest.artifact_id.clone(),
            manifest_digest: model.manifest.manifest_digest,
            input_digest: Digest32::of_bytes(&input),
            validated_at_ms: now,
            prediction,
            authority: AuthorityPosture::DENY_ALL,
        };
        model.last_validated_at = now;
        self.state = Some(model);
        Ok(output)
    }
}
