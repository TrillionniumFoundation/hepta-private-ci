//! Exact new risk-parameter Replay through the original CurrentCut owner.
//! No read capability, copied receipt or hash can construct a live fit entry.

use super::*;
use crate::ObservedGoalErrorDatasetV1;
use crate::SemanticPredictionResultV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SharedReplayConsumerEntryV1;
use codex_hepta_memory::with_shared_replay_sources_v1;

impl HostCurrentCutMemoryV1 {
    pub(crate) async fn read_observed_goal_error_grants(
        &self,
        consumer: &FederationConsumerAccess,
        purpose: &SharedExperiencePurposeV1,
        pins: &[(codex_hepta_contracts::Sha256Digest, u64)],
    ) -> Result<Vec<SharedExperienceUseV1>> {
        self.check_purpose(consumer, purpose)?;
        if !(1..=16).contains(&pins.len()) {
            return Err(E::Invalid("bounded original observed Replay grants"));
        }
        let mut current = self.current.lock().await;
        self.require_current(&mut current)?;
        let mut uses = Vec::new();
        for (policy, revision) in pins {
            let usage = self
                .store
                .read_shared_experience(consumer, policy, purpose)
                .await?;
            if usage.policy_revision() != *revision {
                return Err(E::Fenced("original observed Replay revision changed"));
            }
            uses.push(usage);
        }
        self.require_current(&mut current)?;
        Ok(uses)
    }

    pub(crate) async fn with_observed_goal_error_replay<T>(
        &self,
        dataset: &ObservedGoalErrorDatasetV1,
        consumer: &FederationConsumerAccess,
        purpose: &SharedExperiencePurposeV1,
        expected: &[SharedExperienceUseV1],
        budget: SharedReplayConsumerBudgetV1,
        consume: impl FnOnce(
            &SharedReplayConsumerEntryV1,
            &dyn Fn() -> SemanticPredictionResultV1<()>,
        ) -> SemanticPredictionResultV1<T>,
    ) -> Result<SharedReplayConsumerOutcomeV1<SemanticPredictionResultV1<T>>> {
        self.check_purpose(consumer, purpose)?;
        let mut current = self.current.lock().await;
        self.require_current(&mut current)?;
        let owners = [SharedReplayOwnerV1 {
            store: &self.store,
            expected,
        }];
        let mut result =
            with_shared_replay_sources_v1(consumer, purpose, &owners, budget, |entry| {
                let current = std::cell::RefCell::new(&mut *current);
                let check = || -> SemanticPredictionResultV1<()> {
                    self.require_current(&mut current.borrow_mut())?;
                    entry.check_current()?;
                    dataset.require_current_replay_sources(self, entry)?;
                    Ok(())
                };
                check()?;
                consume(entry, &check)
            })
            .await?;
        if let Err(error) = self.require_current(&mut current)
            && result.source_postcheck.is_ok()
        {
            result.source_postcheck = Err(CognitiveStoreError::Unavailable(format!(
                "original CurrentCut after feedback fit: {error}"
            )));
        }
        Ok(result)
    }
}
