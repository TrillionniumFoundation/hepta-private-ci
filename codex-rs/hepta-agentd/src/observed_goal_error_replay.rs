//! Reopen the original Replay grants. A completion cannot issue or renew them.

use super::ObservedGoalErrorDatasetV1;
use crate::SemanticPredictionResultV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use std::sync::Arc;

pub struct ObservedGoalErrorReplayV1 {
    pub(super) dataset: Arc<ObservedGoalErrorDatasetV1>,
    consumer: FederationConsumerAccess,
    purpose: SharedExperiencePurposeV1,
    pub(super) uses: Vec<SharedExperienceUseV1>,
    budget: SharedReplayConsumerBudgetV1,
}

impl ObservedGoalErrorReplayV1 {
    pub async fn open_original(
        dataset: Arc<ObservedGoalErrorDatasetV1>,
        consumer: FederationConsumerAccess,
        original_preview: &[u8],
        budget: SharedReplayConsumerBudgetV1,
    ) -> SemanticPredictionResultV1<Self> {
        if original_preview.len() > 262144
            || consumer.agent_id() != dataset.owner.memory.owner_agent_id()
        {
            return Err("bounded original self-Replay required".into());
        }
        let preview: serde_json::Value = serde_json::from_slice(original_preview)?;
        let entries = preview["sources"]
            .as_array()
            .ok_or("original Replay sources missing")?;
        if preview["schema"] != "hepta.observed-program-risk-original-preview.v1"
            || entries.len() != dataset.originals.len()
        {
            return Err("original Replay preview changed".into());
        }
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: format!("observed-goal-error:{}", dataset.parent_digest),
            artifact_consumer: consumer.agent_id().clone(),
        };
        let mut pins = Vec::new();
        for entry in entries {
            pins.push((
                Sha256Digest::parse(entry["policy_id"].as_str().ok_or("policy missing")?)?,
                entry["policy_revision"]
                    .as_u64()
                    .ok_or("policy revision missing")?,
            ));
        }
        let uses = dataset
            .owner
            .memory
            .read_observed_goal_error_grants(&consumer, &purpose, &pins)
            .await?;
        let value = Self {
            dataset,
            consumer,
            purpose,
            uses,
            budget,
        };
        value.with_current(|check| check()).await?;
        Ok(value)
    }

    pub(super) async fn with_current<T>(
        &self,
        consume: impl FnOnce(
            &dyn Fn() -> SemanticPredictionResultV1<()>,
        ) -> SemanticPredictionResultV1<T>,
    ) -> SemanticPredictionResultV1<T> {
        let result = self
            .dataset
            .owner
            .memory
            .with_observed_goal_error_replay(
                &self.dataset,
                &self.consumer,
                &self.purpose,
                &self.uses,
                self.budget,
                |_entry, check| consume(check),
            )
            .await?;
        // A result with a failed postcheck is retained by the original attempt
        // journal, but never returned as a presently usable research score.
        result.source_postcheck?;
        result.outcome
    }
}
