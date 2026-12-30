//! Validate retained-model observations without manufacturing a successor.

use crate::LearningIterationCoordinatorV1;
use crate::LearningIterationError;
use crate::LearningIterationObservationV1;

pub(super) fn validate(
    coordinator: &LearningIterationCoordinatorV1,
    observation: &LearningIterationObservationV1,
) -> Result<bool, LearningIterationError> {
    let snapshot = coordinator.snapshot();
    let request = &snapshot.request;
    let selected = request.selected_bundle.digest()?;
    match observation {
        LearningIterationObservationV1::TrainingRetained {
            retained_bundle,
            dataset,
            update_rule,
            steps,
            milliseconds,
            artifact_bytes,
        } => {
            let source = snapshot.receipts.get(1).map(|receipt| &receipt.observation);
            Ok(*retained_bundle == selected
                && !update_rule.is_zero()
                && matches!(source, Some(LearningIterationObservationV1::Dataset { snapshot_digest, .. }) if dataset == snapshot_digest)
                && *steps <= request.budget.maximum_training_steps
                && *milliseconds <= request.budget.maximum_training_milliseconds
                && *artifact_bytes <= request.budget.maximum_artifact_bytes)
        }
        LearningIterationObservationV1::RetainedModelEvaluation {
            retained_bundle,
            evaluation_profile,
        } => {
            let training = snapshot.receipts.get(2).map(|receipt| &receipt.observation);
            Ok(*retained_bundle == selected
                && *evaluation_profile == request.evaluation_profile
                && coordinator.candidate().is_none()
                && matches!(training, Some(LearningIterationObservationV1::TrainingRetained { retained_bundle: observed, .. }) if observed == retained_bundle))
        }
        LearningIterationObservationV1::Experience { .. }
        | LearningIterationObservationV1::Dataset { .. }
        | LearningIterationObservationV1::Training { .. }
        | LearningIterationObservationV1::Evaluation { .. }
        | LearningIterationObservationV1::Proposal { .. }
        | LearningIterationObservationV1::Selection { .. }
        | LearningIterationObservationV1::NextUse { .. }
        | LearningIterationObservationV1::RetainedModelNextUse { .. } => {
            Err(LearningIterationError::WrongStage)
        }
    }
}
