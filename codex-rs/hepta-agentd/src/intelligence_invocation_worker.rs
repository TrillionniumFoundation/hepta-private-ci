//! Blocking host providers use the same supervised owner capacity and original cutoff.
//! State retains all current-owner authentication; provider errors stay typed.

use std::sync::Arc;

use crate::AgentdError;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductError;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::objective_runtime::OwnedPublishedRunStart;

use super::AgentdInvocationBudgetV1;

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_host_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        published: OwnedPublishedRunStart,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.build_host_invocation_with_budget(provider, published)
            .await
            .map(|(invocation, _budget)| invocation)
    }

    pub(crate) async fn build_host_invocation_with_budget(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        published: OwnedPublishedRunStart,
    ) -> Result<(AgentdIntelligenceInvocationV1, AgentdInvocationBudgetV1), AgentdError> {
        let record = published.record().clone();
        self.build_invocation_with_budget(
            &record,
            move || provider.build(&published.as_view()),
            invocation_error,
        )
        .await
    }
}

fn invocation_error(error: AgentdIntelligenceProductError) -> AgentdError {
    AgentdError::Protocol(format!("canonical intelligence invocation failed: {error}"))
}
