//! Exact artifact bindings around the original authenticated execution store.
//! A completed result is read through its original owner; pending work is not
//! repeated and a public holdout receipt never authorizes another release.
use super::*;
use crate::ProductEvaluationExecutionAttestorV1;
use crate::ProductEvaluationExecutionErrorV1;
use crate::ProductEvaluationExecutionRequestV1;
use crate::ProductEvaluationExecutionStoreV1;

impl ProductArtifactEvaluationPlanV1 {
    fn check_execution_request(
        &self,
        request: &ProductEvaluationExecutionRequestV1<'_>,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<(), ProductEvaluationError> {
        if artifacts.candidate.identity() != self.candidate
            || artifacts.baseline.identity() != self.baseline
            || request.plan != &self.product
        {
            return Err(ProductEvaluationError::Binding(
                "artifact execution identity",
            ));
        }
        Ok(())
    }
}

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Execute a new artifact-bound claim, or authenticate its exact completion.
    /// Existing pending/unknown work is refused by the original execution owner.
    /// Repeating a completed request cannot call the adapter or attestor again.
    pub fn evaluate_or_readback_artifact_temporal_comparison<
        P: ProductArtifactHoldoutProviderV1,
        E: ProductEvaluationExecutionStoreV1,
        A: ProductEvaluationExecutionAttestorV1,
    >(
        &mut self,
        plan: &ProductArtifactEvaluationPlanV1,
        request: &ProductEvaluationExecutionRequestV1<'_>,
        artifacts: ProductArtifactPairV1<'_>,
        provider: &mut P,
        executions: &mut E,
        attestor: &mut A,
    ) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationExecutionErrorV1> {
        plan.check_execution_request(request, artifacts)?;
        self.evaluate_or_readback_temporal_comparison(
            request,
            &mut BoundProvider {
                host: provider,
                artifacts,
            },
            executions,
            attestor,
        )
    }

    /// Read only an existing completed artifact evaluation. No provider or
    /// signing capability is accepted, and missing/pending execution stays an
    /// error. The recorded receipt and original evaluator signature are retained.
    pub fn readback_artifact_temporal_comparison(
        &mut self,
        plan: &ProductArtifactEvaluationPlanV1,
        request: &ProductEvaluationExecutionRequestV1<'_>,
        artifacts: ProductArtifactPairV1<'_>,
        executions: &mut impl ProductEvaluationExecutionStoreV1,
    ) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationExecutionErrorV1> {
        plan.check_execution_request(request, artifacts)?;
        self.readback_temporal_comparison(request, executions)
    }
}
