//! The same Starting/Fleet owner gate for rich-manifest model loading.

use super::*;

impl AgentdConfig {
    pub(crate) fn require_selected_startup_admission(&self) -> Result<(), AgentdError> {
        self.require_current_ranker_host()?;
        if self.cognitive_ranker.is_some()
            || self.shared_terminal_process_bootstrap.is_some()
            || self.shared_terminal_bootstrap.is_some()
            || self.intuition_policy_host.is_some()
            || self.plasticity_bootstrap.is_some()
            || self.cognitive_retrieval_learning.is_some()
        {
            return Err(AgentdError::Invalid(
                "selected startup conflicts with existing composition".to_string(),
            ));
        }
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn load_live_dataset_cognitive_ranker(
        &self,
        snapshot: File,
        payload: File,
        selected: codex_hepta_learning_artifacts::PinnedCandidateSpec,
        model_pin: codex_hepta_bellman_operator::TabularPayloadPinV1,
        current: std::sync::Arc<dyn crate::CurrentCognitiveRegistry>,
        selection: codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1,
        selection_trust: std::sync::Arc<dyn crate::CurrentCognitiveSelectionTrust>,
        binding: codex_hepta_learning_artifacts::LiveArtifactDatasetBindingV1,
    ) -> Result<std::sync::Arc<crate::PinnedCognitiveRanker>, AgentdError> {
        if self.cognitive_ranker.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive ranker already configured".to_string(),
            ));
        }
        self.require_current_ranker_host()?;
        let ranker = crate::PinnedCognitiveRanker::load_live_dataset_for_config(
            self,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            selection,
            selection_trust,
            binding,
        )
        .map_err(AgentdError::Invalid)?;
        self.require_current_ranker_host()?;
        Ok(std::sync::Arc::new(ranker))
    }
}
