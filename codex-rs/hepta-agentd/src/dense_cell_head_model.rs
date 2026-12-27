//! Cold-load ordinary dense heads through the existing signed artifact owner.
//!
//! This closes a codec/loader seam, not production model-update authorization.
//! Registered lineage commitments do not attest an original fit. Model selection,
//! adoption, FinalUse and any production effect remain separate owner decisions.

use std::fs::File;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::CellHeadArtifactError;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::SharedTerminalCellError;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "dense_cell_head_profile.rs"]
mod profile;
pub use profile::DenseCellHeadLoadSpecV1;
pub use profile::DenseCellHeadProfileV1;
use profile::registry_pin;

#[derive(Debug, thiserror::Error)]
pub enum DenseCellHeadLoadErrorV1 {
    #[error("dense Cell head binding: {0}")]
    Binding(&'static str),
    #[error("dense Cell head manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("dense Cell head artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("dense Cell head artifact pin: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("dense Cell head codec: {0}")]
    Codec(#[from] CellHeadArtifactError),
    #[error("dense Cell head evaluation: {0}")]
    Evaluation(#[from] CellHeadError),
    #[error("dense Cell head Replay source: {0}")]
    Source(#[from] SharedTerminalCellError),
}

/// Numerical advice only. The caller separately admits the real feature batch;
/// a matching encoder digest does not authenticate its upstream observations.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DenseCellHeadPredictionV1 {
    pub artifact_id: StableId,
    pub manifest_digest: Digest32,
    pub request_id: StableId,
    pub input_digest: Digest32,
    pub feature_digest: Digest32,
    pub candidate_ids: Vec<StableId>,
    pub output: CellHeadOutputV1,
    pub authority: AuthorityPosture,
}

/// Current-use guarded decoded bytes. A failed refresh or evaluation permanently
/// drops this consumer; reloading requires current original-owner checks again.
pub struct PublishedDenseCellHeadV1 {
    state: Option<DenseCellState>,
}

struct DenseCellState {
    source: SharedExperienceUseV1,
    manifest: ValidatedArtifactManifestV2,
    parent: ValidatedArtifactManifestV2,
    artifact: CellHeadArtifactV1,
    candidate_ids: Vec<StableId>,
    cache: RevalidatingCandidate,
    trust_digest: Digest32,
}

fn current_registry(
    owner: &LearningArtifactOwnerService,
    manifest: &ValidatedArtifactManifestV2,
    parent: &ValidatedArtifactManifestV2,
    source: &SharedExperienceUseV1,
    mut clock: impl FnMut() -> Result<u64, SharedTerminalCellError>,
) -> Result<VerifiedCurrentRegistryViewV1, DenseCellHeadLoadErrorV1> {
    let now = clock()?;
    if !owner.status(now).ready {
        return Err(DenseCellHeadLoadErrorV1::Binding(
            "artifact owner unavailable",
        ));
    }
    for value in [parent, manifest] {
        if owner
            .withdrawal_registry()
            .admit_manifest(value.manifest.clone(), now)?
            != *value
        {
            return Err(DenseCellHeadLoadErrorV1::Binding("manifest digest"));
        }
    }
    let current = owner.current_registry_view(now)?;
    for value in [parent, manifest] {
        let pin = registry_pin(value)?;
        if current.registry().manifest(&pin.artifact_id) != Some(&pin)
            || !current.registry().is_eligible(&pin.artifact_id)
        {
            return Err(DenseCellHeadLoadErrorV1::Binding(
                "registered parent or candidate",
            ));
        }
    }
    // CURRENT/head-chain/snapshot reads may block. Every production caller gives
    // the native clock, sampled again after that I/O and before bounded use. The
    // following revalidation is synchronous and performs no file/source reads.
    let now = clock()?;
    source
        .revalidate_time_window(
            i64::try_from(now / 1_000).map_err(|_| DenseCellHeadLoadErrorV1::Binding("clock"))?,
        )
        .map_err(SharedTerminalCellError::from)?;
    for value in [parent, manifest] {
        if owner
            .withdrawal_registry()
            .admit_manifest(value.manifest.clone(), now)?
            != *value
        {
            return Err(DenseCellHeadLoadErrorV1::Binding("manifest digest"));
        }
    }
    if !owner.status(now).ready {
        return Err(DenseCellHeadLoadErrorV1::Binding(
            "artifact owner unavailable",
        ));
    }
    owner.revalidate_current_registry_view(&current, now)?;
    Ok(current)
}

impl DenseCellState {
    fn current(
        &self,
        source: &SharedExperienceUseV1,
        owner: &LearningArtifactOwnerService,
        clock: impl FnMut() -> Result<u64, SharedTerminalCellError>,
    ) -> Result<VerifiedCurrentRegistryViewV1, DenseCellHeadLoadErrorV1> {
        if source != &self.source {
            return Err(DenseCellHeadLoadErrorV1::Binding(
                "Replay source use changed",
            ));
        }
        let current = current_registry(owner, &self.manifest, &self.parent, source, clock)?;
        if current.trust_digest() != self.trust_digest {
            return Err(DenseCellHeadLoadErrorV1::Binding("artifact owner trust"));
        }
        Ok(current)
    }
}

impl AgentdSharedReplayHostV1 {
    /// Load a registered immutable candidate, preserving the original dense
    /// codec. The source read is current Replay use only; it is not a training
    /// grant, a substitute for the attempt journal, or a model adoption token.
    pub async fn load_dense_cell_head(
        &self,
        owner: &LearningArtifactOwnerService,
        spec: DenseCellHeadLoadSpecV1,
        policy_id: &Sha256Digest,
        snapshot: File,
        payload: File,
    ) -> Result<PublishedDenseCellHeadV1, DenseCellHeadLoadErrorV1> {
        if spec.manifest.encoded_size_bytes > MAX_CELL_HEAD_ARTIFACT_BYTES_V1 as u64 {
            return Err(DenseCellHeadLoadErrorV1::Binding(
                "dense payload byte limit",
            ));
        }
        let source = self.read_source(policy_id).await?;
        let clock = SharedTerminalClockV1::NativeMilliseconds;
        let now = clock.now()?;
        let withdrawals = owner.withdrawal_registry();
        let manifest = withdrawals.admit_manifest(spec.manifest.clone(), now)?;
        let parent = withdrawals.admit_manifest(spec.parent_manifest.clone(), now)?;
        spec.check_manifest(&parent, &manifest, &source)?;
        let current = current_registry(owner, &manifest, &parent, &source, || clock.now())?;
        let candidate = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest: registry_pin(&manifest)?,
            },
        )?;
        let artifact = CellHeadArtifactV1::from_bytes(candidate.bytes())?;
        spec.check_head(&artifact)?;
        let trust_digest = current.trust_digest();
        let mut cache = RevalidatingCandidate::new(candidate);
        cache.with_current(current, clock.now()?, |_| ())?;
        let mut state = DenseCellState {
            source,
            manifest,
            parent,
            artifact,
            candidate_ids: spec.action.candidate_ids,
            cache,
            trust_digest,
        };
        // I/O and the second Memory await may advance clocks or revoke a source.
        // These are sequential owner reads, not an atomic distributed use lock.
        let source = self.read_source(policy_id).await?;
        let current = state.current(&source, owner, || clock.now())?;
        state.cache.with_current(current, clock.now()?, |_| ())?;
        Ok(PublishedDenseCellHeadV1 { state: Some(state) })
    }

    /// Evaluate one genuine owner-produced batch only after live source and
    /// registry reads. Retained coordinates cannot be deserialized into a batch.
    /// Value/uncertainty remain inherited numbers, not calibrated utility labels.
    pub async fn predict_dense_cell_head(
        &self,
        model: &mut PublishedDenseCellHeadV1,
        owner: &LearningArtifactOwnerService,
        batch: &SharedFeatureBatchV1,
    ) -> Result<DenseCellHeadPredictionV1, DenseCellHeadLoadErrorV1> {
        let mut state = model
            .state
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let source = self.read_source(state.source.policy_id()).await?;
        let current = state.current(&source, owner, || {
            SharedTerminalClockV1::NativeMilliseconds.now()
        })?;
        let output = state
            .cache
            .with_current(
                current,
                SharedTerminalClockV1::NativeMilliseconds.now()?,
                |_| state.artifact.head().evaluate(batch),
            )??;
        let prediction = DenseCellHeadPredictionV1 {
            artifact_id: state.manifest.manifest.artifact_id.clone(),
            manifest_digest: state.manifest.manifest_digest,
            request_id: batch.request_id().clone(),
            input_digest: batch.input_digest(),
            feature_digest: batch.feature_digest(),
            candidate_ids: state.candidate_ids.clone(),
            output,
            authority: AuthorityPosture::DENY_ALL,
        };
        model.state = Some(state);
        Ok(prediction)
    }
}

#[cfg(test)]
#[path = "dense_cell_head_time_tests.rs"]
mod time_tests;
