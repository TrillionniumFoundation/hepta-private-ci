//! Explicit rich-manifest bridge; the old support-as-dataset contract stays
//! separate. The original Artifact owner supplies the opaque live binding.

use super::*;
use codex_hepta_learning_artifacts::LiveArtifactDatasetBindingV1;

pub(super) enum CognitiveDatasetBindingV1 {
    LegacySupport,
    OriginalOwner(LiveArtifactDatasetBindingV1),
}

impl CognitiveDatasetBindingV1 {
    pub(super) fn require_pin(
        &self,
        selected: &PinnedCandidateSpec,
        pin: &TabularPayloadPinV1,
    ) -> Result<(), String> {
        let matches = match self {
            Self::LegacySupport => selected.manifest.support_digest == pin.dataset_digest,
            Self::OriginalOwner(binding) => {
                binding.manifest() == &selected.manifest
                    && binding.dataset_digest() == pin.dataset_digest
            }
        };
        if !matches {
            return Err("ranker original dataset binding mismatch".to_string());
        }
        Ok(())
    }
}

impl PinnedCognitiveRanker {
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn load_legacy_dataset(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
    ) -> Result<Self, String> {
        Self::load_with_dataset(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            CognitiveDatasetBindingV1::LegacySupport,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn load_live_dataset_for_config(
        config: &crate::AgentdConfig,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        selection: VerifiedSelfEvolutionSelectionV1,
        selection_trust: Arc<dyn CurrentCognitiveSelectionTrust>,
        binding: LiveArtifactDatasetBindingV1,
    ) -> Result<Self, String> {
        let receipt = selection.receipt();
        if selected.manifest.artifact_id != receipt.candidate_id
            || selected.manifest.generation != receipt.candidate_generation
            || selected.manifest.content_digest != receipt.candidate_artifact_digest
            || selected.manifest.objective_digest != receipt.objective_digest
            || binding.dataset_digest() != receipt.dataset_digest
            || model_pin.dataset_digest != receipt.dataset_digest
            || binding.manifest() != &selected.manifest
        {
            return Err("rich selected ranker differs from original admission".to_string());
        }
        let authority = CurrentCognitiveSelectionV1 {
            selection,
            current: selection_trust,
        };
        authority.require_current()?;
        let identity = config.identity();
        let mut value = Self::load_with_dataset(
            identity.agent_id.clone(),
            identity.spawn_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            CognitiveDatasetBindingV1::OriginalOwner(binding),
        )?;
        value.selection = Some(authority);
        value.revalidate()?;
        Ok(value)
    }

    pub(super) fn require_selection_current(&self) -> Result<(), String> {
        if let Some(selection) = &self.selection
            && let Err(error) = selection.require_current()
        {
            self.metrics
                .revalidation_failures
                .fetch_add(1, Ordering::Relaxed);
            return Err(error);
        }
        Ok(())
    }
}
