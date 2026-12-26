use std::sync::Arc;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ObjectiveMemoryInputHostV1;

use crate::extension::HeptaMemoryThreadState;

/// One physical-input claimant per installed Memory extension. A staged
/// Objective scope is mandatory; its refusal never falls through to recall.
pub(crate) struct ObjectiveMemoryInputRouter {
    pub(crate) objective: ObjectiveMemoryInputHostV1,
    pub(crate) automatic: Arc<dyn EphemeralModelInputContributor>,
}

impl EphemeralModelInputContributor for ObjectiveMemoryInputRouter {
    fn objective_memory_input_host(&self) -> Option<ObjectiveMemoryInputHostV1> {
        Some(self.objective.clone())
    }

    fn is_active(&self, thread: &ExtensionData, turn: &ExtensionData) -> bool {
        self.objective.is_active(thread, turn) || self.automatic.is_active(thread, turn)
    }

    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            if self
                .objective
                .is_active(input.thread_store, input.turn_store)
            {
                if !input
                    .thread_store
                    .get::<HeptaMemoryThreadState>()
                    .is_some_and(|state| state.attachment_proposal_enabled)
                {
                    return Err(ModelProviderPolicyError::new(
                        "objective_memory_feature_scope_unavailable",
                        "Objective Memory requires the original governance, Memory and read-only feature scope",
                    ));
                }
                return self.objective.contribute(input).await;
            }
            if self
                .automatic
                .is_active(input.thread_store, input.turn_store)
            {
                self.automatic.contribute(input).await
            } else {
                Ok(None)
            }
        })
    }
}

#[cfg(test)]
#[path = "objective_memory_input_tests.rs"]
mod tests;
