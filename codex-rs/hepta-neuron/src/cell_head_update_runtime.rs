//! Optional actual-output gate on the same concrete update port.
use super::{CellHeadRidgeUpdatePortV1, CellHeadUpdateAttemptCostV1,
    CellHeadUpdateBindingV1, CellHeadUpdateSolverV1};
use crate::{CellExecutionError, CellHeadLearningDeclarationV1,
    CellHeadQ24ObjectiveChangeV1, CellHeadRidgeCandidateV1,
    CellHeadRuntimeObjectiveAttemptV1, CellHeadRuntimeObjectiveErrorV1,
    CellHeadV1, TrajectoryHeadBatchV1};
use crate::cell_head_runtime_objective::check_runtime_objective;

impl<'a> CellHeadRidgeUpdatePortV1<'a> {
    /// Require both the original represented objective and actual native-output
    /// regularized objective to decrease on these exact retained observations.
    /// This creates no observation, source permission, inference or adoption.
    pub fn new_dual_q24(
        source: &'a CellHeadV1,
        declaration: &'a CellHeadLearningDeclarationV1,
        dataset: &'a TrajectoryHeadBatchV1,
        binding: CellHeadUpdateBindingV1,
        solver: CellHeadUpdateSolverV1,
    ) -> Result<Self, CellExecutionError> {
        if binding.dataset_digest != dataset.digest() {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let mut port = Self::new_strict_q24(
            source, declaration, dataset.statistics(), binding, solver,
        )?;
        port.runtime_dataset = Some(dataset);
        Ok(port)
    }

    pub(super) fn check_runtime(
        &self,
        candidate: &CellHeadRidgeCandidateV1,
        represented: Option<&CellHeadQ24ObjectiveChangeV1>,
        cost: &mut CellHeadUpdateAttemptCostV1,
    ) -> Result<Option<CellHeadRuntimeObjectiveAttemptV1>, CellExecutionError> {
        let Some(dataset) = self.runtime_dataset else { return Ok(None); };
        let represented = represented.ok_or(CellExecutionError::ModelBindingMismatch)?;
        let attempt = check_runtime_objective(
            self.source, candidate, dataset, self.solver.lambda_q24, represented,
        );
        cost.runtime_objective = Some(attempt.clone());
        attempt.result().as_ref().map_err(|error| match error {
            CellHeadRuntimeObjectiveErrorV1::Binding => CellExecutionError::ModelBindingMismatch,
            CellHeadRuntimeObjectiveErrorV1::ArithmeticOverflow => CellExecutionError::CapacityExceeded,
            CellHeadRuntimeObjectiveErrorV1::Head(_) => CellExecutionError::InvalidInput,
        })?;
        Ok(Some(attempt))
    }
}
