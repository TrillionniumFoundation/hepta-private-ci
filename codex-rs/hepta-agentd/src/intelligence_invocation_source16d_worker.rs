//! Source16d providers retain the same original supervised invocation window.

use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_source16d_evaluation_invocation(
        &self,
        provider: Arc<dyn crate::AgentdSource16dEvaluationInvocationProviderV1>,
        identity: AgentdIdentity,
        record: RunStartRecordV1,
    ) -> Result<crate::AgentdSource16dEvaluationInvocationV1, AgentdError> {
        let window = InvocationWindow::new(&record).map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        let worker_window = window.clone();
        let result = self
            .run_owner_work_until(window.deadline, move || {
                worker_window.require_live()?;
                let result = provider.build(&identity, &record);
                worker_window.require_live()?;
                // Preserve the provider's typed error while the original window is live.
                Ok(result)
            })
            .await
            .map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        result
    }
}
