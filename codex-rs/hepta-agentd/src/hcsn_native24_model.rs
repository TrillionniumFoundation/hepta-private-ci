//! Read-only native24 consumption using existing Replay, selection and CURRENT.
//! No source permission, selector, publication, adoption or Chain action is minted.

use std::fs::File;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactSelectionError;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::load_selected_candidate;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::HcsnNative24CyclicErrorV1;
use codex_hepta_neuron::HcsnNative24CyclicOutputV1;
use codex_hepta_neuron::HcsnNative24CyclicProfileV1;
use codex_hepta_neuron::HcsnNative24CyclicScopeV1;
use codex_hepta_neuron::HcsnNative24CyclicV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::SharedTerminalCellError;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Family pins for an already published manifest, independent of permissions.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnNative24ModelProfileV1 {
    pub schema: Digest32,
    pub runtime: Digest32,
    pub device: Digest32,
    pub objective: Digest32,
    pub compatibility: Digest32,
    pub normalization: Digest32,
}

impl HcsnNative24ModelProfileV1 {
    /// Exact Replay purpose reserved for this family. Other scopes do not imply it.
    pub const fn parameter_scope() -> &'static str {
        "native.hcsn.native24-cyclic.v1"
    }

    pub fn fixed_contexts() -> Self {
        let pin = |name: &str| Digest32::of_bytes(name.as_bytes());
        Self {
            schema: pin("hepta.hcsn.native24-cyclic.v1.HCSNCY01.248-bytes.six-f64-be"),
            runtime: HcsnNative24CyclicProfileV1::FixedUpwindHostF64.digest(),
            device: pin("hepta.hcsn.native24-cyclic.v1.native-cpu.host-f64-tanh"),
            objective: pin("hepta.hcsn.native24-cyclic.v1.five-fixed-boundary-outputs"),
            compatibility: pin("hepta.hcsn.native24-cyclic.v1.two-affine-owners.no-state"),
            normalization: pin("hepta.hcsn.native24-cyclic.v1.raw-contexts.no-normalization"),
        }
    }

    /// Commit an actual owner-issued Replay use; this cannot create that use.
    pub fn source_use_digest(
        source: &SharedExperienceUseV1,
    ) -> Result<Digest32, HcsnNative24ModelErrorV1> {
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = source.purpose()
        else {
            return Err(HcsnNative24ModelErrorV1::Binding("Replay purpose"));
        };
        if parameter_scope.as_str() != Self::parameter_scope()
            || artifact_consumer != source.consumer().agent_id()
        {
            return Err(HcsnNative24ModelErrorV1::Binding(
                "native24 Replay parameter scope",
            ));
        }
        let support = source.source_support_digest();
        let mut bytes = b"hepta.hcsn.native24-cyclic.source-use.v1\0".to_vec();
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
pub enum HcsnNative24ModelErrorV1 {
    #[error("native24 binding: {0}")]
    Binding(&'static str),
    #[error("native24 manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("native24 owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("native24 selection: {0}")]
    Selection(#[from] ArtifactSelectionError),
    #[error("native24 pin: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("native24 numeric payload: {0}")]
    Payload(#[from] HcsnNative24CyclicErrorV1),
    #[error("native24 Replay source: {0}")]
    Source(#[from] SharedTerminalCellError),
}

/// Numeric advice only. Provenance pins do not establish training or fitness.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnNative24ModelPredictionV1 {
    pub artifact_id: StableId,
    pub manifest_digest: Digest32,
    pub selection_digest: Digest32,
    pub scope: HcsnNative24CyclicScopeV1,
    pub outputs: [HcsnNative24CyclicOutputV1; 5],
    pub authority: AuthorityPosture,
}

/// Bounded cold-load proposal. Trust roots are supplied only by bootstrap.
pub struct HcsnNative24LoadV1 {
    pub manifest: LearningArtifactManifestV2,
    pub selection: SignedArtifactSelectionV1,
    pub scope: HcsnNative24CyclicScopeV1,
    pub policy_id: Sha256Digest,
    pub snapshot: File,
    pub payload: File,
}

pub(crate) struct PublishedHcsnNative24ModelV1 {
    state: Option<Native24State>,
}

struct Native24State {
    source: SharedExperienceUseV1,
    manifest: ValidatedArtifactManifestV2,
    model: HcsnNative24CyclicV1,
    cache: RevalidatingCandidate,
    owner_trust: Digest32,
    selection_trust: Digest32,
}

fn current_manifest(
    owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    now: u64,
) -> Result<(ValidatedArtifactManifestV2, VerifiedCurrentRegistryViewV1), HcsnNative24ModelErrorV1>
{
    if !owner.status(now).ready {
        return Err(HcsnNative24ModelErrorV1::Binding(
            "artifact owner unavailable",
        ));
    }
    Ok((
        owner.withdrawal_registry().admit_manifest(manifest, now)?,
        owner.current_registry_view(now)?,
    ))
}

impl Native24State {
    fn current(
        &self,
        source: &SharedExperienceUseV1,
        owner: &LearningArtifactOwnerService,
        selector: &ArtifactSelectionVerifierV1,
        signed: &SignedArtifactSelectionV1,
        now: u64,
    ) -> Result<(VerifiedCurrentRegistryViewV1, Digest32), HcsnNative24ModelErrorV1> {
        // This checks elapsed time after the owner-backed await, not a global
        // revocation lock. Every use still requires a fresh owner-backed read.
        source
            .revalidate_time_window(
                i64::try_from(now / 1_000)
                    .map_err(|_| HcsnNative24ModelErrorV1::Binding("native clock range"))?,
            )
            .map_err(SharedTerminalCellError::from)?;
        if source != &self.source || selector.trust_digest() != self.selection_trust {
            return Err(HcsnNative24ModelErrorV1::Binding(
                "source use or selection trust changed",
            ));
        }
        let (manifest, current) = current_manifest(owner, self.manifest.manifest.clone(), now)?;
        if manifest != self.manifest || current.trust_digest() != self.owner_trust {
            return Err(HcsnNative24ModelErrorV1::Binding(
                "manifest or owner trust changed",
            ));
        }
        let selected = selector.verify(signed, &current, now)?;
        if selected.artifact_id() != &self.manifest.manifest.artifact_id {
            return Err(HcsnNative24ModelErrorV1::Binding(
                "selected artifact changed",
            ));
        }
        owner.revalidate_current_registry_view(&current, now)?;
        Ok((current, selected.selection_digest()))
    }
}

impl AgentdSharedReplayHostV1 {
    pub(crate) async fn load_native24_cyclic(
        &self,
        owner: &LearningArtifactOwnerService,
        selector: &ArtifactSelectionVerifierV1,
        request: HcsnNative24LoadV1,
    ) -> Result<PublishedHcsnNative24ModelV1, HcsnNative24ModelErrorV1> {
        self.require_parameter_scope(HcsnNative24ModelProfileV1::parameter_scope())?;
        let HcsnNative24LoadV1 {
            manifest,
            selection,
            scope,
            policy_id,
            snapshot,
            payload,
        } = request;
        let source = self.read_source(&policy_id).await?;
        let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
        let (validated, current) = current_manifest(owner, manifest, now)?;
        let value = &validated.manifest;
        let profile = HcsnNative24ModelProfileV1::fixed_contexts();
        let required_lineage = [
            scope.session,
            scope.physical_source,
            scope.owner_results[0],
            scope.owner_results[1],
            scope.boundary,
            HcsnNative24ModelProfileV1::source_use_digest(&source)?,
        ];
        if value.kind != ArtifactKind::Model
            || value.encoded_size_bytes != 248
            || value.predecessor_ids.len() > 1
            || value.bytes_digest != scope.artifact
            || value.schema_profile_digest != profile.schema
            || value.runtime_tuple_digest != profile.runtime
            || value.device_profile_digest != profile.device
            || value.objective_class_digest != profile.objective
            || value.compatibility_digest != profile.compatibility
            || value.normalization_digest != profile.normalization
            || required_lineage
                .iter()
                .any(|pin| pin.is_zero() || !value.lineage_digests.contains(pin))
        {
            return Err(HcsnNative24ModelErrorV1::Binding(
                "model family, scope or Replay lineage",
            ));
        }
        let pin = ArtifactManifest {
            artifact_id: value.artifact_id.clone(),
            kind: value.kind,
            generation: value.generation,
            predecessor_id: value.predecessor_ids.first().cloned(),
            content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest,
            support_digest: validated.manifest_digest,
            producer_id: value.producer_id.clone(),
            compatibility_digest: value.compatibility_digest,
            encoded_size_bytes: value.encoded_size_bytes,
        };
        if current.registry().manifest(&pin.artifact_id) != Some(&pin) {
            return Err(HcsnNative24ModelErrorV1::Binding("registered V2 manifest"));
        }
        let selected = selector.verify(&selection, &current, now)?;
        if selected.artifact_id() != &pin.artifact_id {
            return Err(HcsnNative24ModelErrorV1::Binding("selected artifact"));
        }
        let owner_trust = current.trust_digest();
        let mut cache = load_selected_candidate(snapshot, payload, selected)?;
        owner.revalidate_current_registry_view(
            &current,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
        )?;
        let model = cache.with_current(
            current,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
            |bytes| HcsnNative24CyclicV1::load(bytes, scope),
        )??;
        let mut state = Native24State {
            source,
            manifest: validated,
            model,
            cache,
            owner_trust,
            selection_trust: selector.trust_digest(),
        };
        let source = self.read_source(&policy_id).await?;
        let (current, _) = state.current(
            &source,
            owner,
            selector,
            &selection,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
        )?;
        state.cache.with_current(
            current,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
            |_| (),
        )?;
        Ok(PublishedHcsnNative24ModelV1 { state: Some(state) })
    }

    pub(crate) async fn predict_native24_cyclic(
        &self,
        model: &mut PublishedHcsnNative24ModelV1,
        owner: &LearningArtifactOwnerService,
        selector: &ArtifactSelectionVerifierV1,
        signed: &SignedArtifactSelectionV1,
    ) -> Result<HcsnNative24ModelPredictionV1, HcsnNative24ModelErrorV1> {
        let mut state = model
            .state
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        self.require_parameter_scope(HcsnNative24ModelProfileV1::parameter_scope())?;
        let source = self.read_source(state.source.policy_id()).await?;
        let (current, selection_digest) = state.current(
            &source,
            owner,
            selector,
            signed,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
        )?;
        let outputs = state.cache.with_current(
            current,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
            |_| state.model.predict_fixed_contexts(),
        )??;
        let prediction = HcsnNative24ModelPredictionV1 {
            artifact_id: state.manifest.manifest.artifact_id.clone(),
            manifest_digest: state.manifest.manifest_digest,
            selection_digest,
            scope: state.model.scope(),
            outputs,
            authority: AuthorityPosture::DENY_ALL,
        };
        model.state = Some(state);
        Ok(prediction)
    }
}
