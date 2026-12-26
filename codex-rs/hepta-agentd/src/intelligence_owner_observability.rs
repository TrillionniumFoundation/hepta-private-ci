//! Observe the actual port invocation; errors, receipts and owner budgets remain unchanged.

use super::*;
use std::sync::Arc;

pub(super) struct ObservedAgentdOwnerPortsV1 {
    inner: AgentdOwnerPortsV1,
    telemetry: Arc<crate::AgentdIntelligenceTelemetryV1>,
}

impl ObservedAgentdOwnerPortsV1 {
    pub(super) fn new(
        inner: AgentdOwnerPortsV1,
        telemetry: Arc<crate::AgentdIntelligenceTelemetryV1>,
    ) -> Self {
        Self { inner, telemetry }
    }

    pub(super) fn take_cell_policy(&mut self) -> Option<crate::AgentdCellScoredPolicyV1> {
        self.inner.take_cell_policy()
    }

    fn observe(
        &self,
        stage: CanonicalStageV1,
        started: Instant,
        result: Result<CanonicalPortReceiptV1, CanonicalPortFailureV1>,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        self.telemetry.record_stage_latency(
            stage,
            u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX),
        );
        if let Err(error) = &result {
            self.telemetry.record_stage_failure(stage, error.class);
        }
        result
    }
}

impl CanonicalOwnerPortsV1 for ObservedAgentdOwnerPortsV1 {
    fn validate_objective(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let result = self.inner.validate_objective(input);
        self.observe(CanonicalStageV1::ObjectiveValidated, started, result)
    }

    fn evaluate_utility(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let result = self.inner.evaluate_utility(input);
        self.observe(CanonicalStageV1::UtilityEvaluated, started, result)
    }

    fn collect_neural_signal(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let result = self.inner.collect_neural_signal(input);
        self.observe(CanonicalStageV1::NeuralSignalCollected, started, result)
    }

    fn build_prompt_portfolio(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let result = self.inner.build_prompt_portfolio(input);
        self.observe(CanonicalStageV1::PromptPortfolioBuilt, started, result)
    }

    fn decide_intuition(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let result = self.inner.decide_intuition(input);
        self.observe(CanonicalStageV1::IntuitionDecided, started, result)
    }

    fn compile_context(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let result = self.inner.compile_context(input);
        self.observe(CanonicalStageV1::ContextCompiled, started, result)
    }

    fn evaluate_candidate(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let result = self.inner.evaluate_candidate(input);
        self.observe(CanonicalStageV1::EvaluationAdmitted, started, result)
    }
}
