//! Existing test-only runner entry points; production uses the owned budget path.

use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    // The permit belongs to the worker, not the request future. Aborting a
    // running spawn_blocking task cannot stop its computation; releasing its
    // permit on request timeout would allow unbounded abandoned work.
    pub(in crate::intelligence_product) fn spawn_owner_work<F, T>(
        &self,
        work: F,
    ) -> Result<tokio::task::JoinHandle<T>, AgentdIntelligenceProductError>
    where
        F: FnOnce() -> T + Send + 'static,
        T: Send + 'static,
    {
        let permit = std::sync::Arc::clone(&self.worker_slots)
            .try_acquire_owned()
            .map_err(|_| AgentdIntelligenceProductError::Busy)?;
        Ok(tokio::task::spawn_blocking(move || {
            let _permit = permit;
            work()
        }))
    }

    /// The signed ObjectiveStart path supplies the previously revalidated durable
    /// RunStart. Its Running epoch may differ from the daemon's process spawn.
    pub(crate) async fn prepare_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_for_run_start_with_evaluation(record, request, inputs, None)
            .await
    }

    /// The authenticated ObjectiveStart provider opens the evaluator port;
    /// evidence is requested later for the actual selected/context-bound use.
    pub(crate) async fn prepare_for_run_start_with_evaluation(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        evaluation: Option<Box<dyn AgentdSelectedEvaluationPortV1>>,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_with_run_fence(
            request,
            inputs,
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            evaluation,
        )
        .await
    }
}
