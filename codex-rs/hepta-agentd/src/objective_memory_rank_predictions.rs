//! Bind a fresh typed prediction to the original signed Objective and actual
//! Memory read. No score is normalized, copied across rows, or admitted to
//! Context; each prediction retains the model's learned/synthetic/authority tags.

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_types::AuthorityPosture;

use crate::AgentdError;
use crate::CognitiveContextItem;
use crate::ObjectiveMemoryCandidatesV1;
use crate::cognitive_ranker::CognitiveRankPredictionsV1;

use super::AgentdOwnedMemoryCandidatesV1;
use super::context::owned_copy;
use super::context::same_context_payload;
use super::unavailable;

#[path = "objective_memory_context_values.rs"]
mod context_values;
pub use context_values::AgentdMemoryContextValuesV1;

/// Immutable observation, not a lease permitting later use. Predictions are
/// in the exact candidate order of both retained Memory observations. Their
/// action IDs bind each actual Memory ID, revision and content digest; the
/// sensor ID binds the original query. Re-observe before any later use.
pub struct AgentdMemoryRankPredictionsV1 {
    original: AgentdOwnedMemoryCandidatesV1,
    current: AgentdOwnedMemoryCandidatesV1,
    values: CognitiveRankPredictionsV1,
}

impl AgentdMemoryRankPredictionsV1 {
    #[must_use]
    pub fn original_observation(&self) -> &ObjectiveMemoryCandidatesV1 {
        &self.original.response
    }

    #[must_use]
    pub fn current_observation(&self) -> &ObjectiveMemoryCandidatesV1 {
        &self.current.response
    }

    #[must_use]
    pub fn model_pin(&self) -> &TabularPayloadPinV1 {
        &self.values.model_pin
    }

    /// These are the original FixedQ32 targets, not calibrated Context utility.
    #[must_use]
    pub fn predictions(&self) -> &[TabularOperatorPredictionV1] {
        &self.values.predictions
    }

    #[must_use]
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl AgentdOwnedMemoryCandidatesV1 {
    /// Recompute values with the original model owner, then repeat the complete
    /// Memory read and ranking. A selected subset cannot bypass an earlier
    /// whole-group abstention. Both full read receipts remain unchanged.
    pub async fn observe_rank_predictions(
        &self,
    ) -> Result<AgentdMemoryRankPredictionsV1, AgentdError> {
        if self.response.candidates.is_empty() || !self.response.selected_rank_policy_applied {
            return Err(unavailable(
                "the original complete Memory ranking did not apply",
            ));
        }
        let state = self
            .source
            .owner
            .upgrade()
            .ok_or_else(|| unavailable("the original Agentd owner retired"))?;
        self.source.require_current(&state)?;
        let ranker = state
            .cognitive_ranker
            .get()
            .cloned()
            .ok_or_else(|| unavailable("the original Memory ranker is unavailable"))?;
        let owner = state.identity().agent_id.clone();
        let generation = self.source.expected.generation();
        let query = self.query.clone();
        let items: Vec<_> = self
            .response
            .candidates
            .iter()
            .map(|item| CognitiveContextItem {
                memory_id: item.memory_id.clone(),
                revision: item.revision,
                content: String::new(),
                content_sha256: item.content_sha256.clone(),
            })
            .collect();
        // Do not retain the daemon while the blocking worker observes this
        // bounded immutable model input. The source remains a weak capability.
        drop(state);
        let values = tokio::task::spawn_blocking(move || {
            ranker.observe_predictions(&owner, generation, &query, &items)
        })
        .await
        .map_err(|error| unavailable(&format!("prediction worker: {error}")))?
        .map_err(|error| unavailable(&format!("original ranker: {error}")))?
        .ok_or_else(|| unavailable("the complete prediction group contains an unsupported cell"))?;
        let policy_digest = values.model_pin.payload_digest.to_string();
        if self.response.selected_rank_policy_digest.as_deref() != Some(policy_digest.as_str()) {
            return Err(unavailable(
                "the model pin differs from the original Memory policy",
            ));
        }
        let current = self.refresh().await?;
        if !same_context_payload(&self.response, &current.response) {
            return Err(unavailable(
                "the Memory payload or full ranking changed during prediction",
            ));
        }
        // The full fresh read rechecks the original model CURRENT and signed
        // Objective after every await, including the final SQLite/owner gates.
        Ok(AgentdMemoryRankPredictionsV1 {
            original: owned_copy(self),
            current,
            values,
        })
    }
}
