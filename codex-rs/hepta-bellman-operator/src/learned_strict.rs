//! Strict admission wrapper for the simplest-sufficient tabular operator.
//!
//! The original V1 functions remain available. This additive surface rejects
//! duplicate underlying evidence even when callers relabel samples. Fitting uses
//! the original learner's admission and cancellation checks before sample work.
//! Prediction uses the artifact's canonical cell ordering for binary lookup after
//! bounded
//! structural validation on every call. Use LoadedTabularOperatorV1 for once-validated
//! persisted candidates and O(log n) repeated lookups.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::StableId;

use crate::LearnedOperatorError;
use crate::TabularOperatorArtifactV1;
use crate::TabularOperatorPlanV1;
use crate::TabularOperatorPredictionV1;
use crate::WorkControlV1;
use crate::fit_tabular_operator;
use crate::fit_tabular_operator_controlled_v3;
use crate::learned::validate_tabular_artifact;

pub fn fit_tabular_operator_strict_v2(
    plan: TabularOperatorPlanV1,
) -> Result<TabularOperatorArtifactV1, StrictLearnedOperatorError> {
    Ok(fit_tabular_operator(plan)?)
}

pub fn fit_tabular_operator_strict_controlled_v3(
    plan: TabularOperatorPlanV1,
    control: &WorkControlV1,
) -> Result<TabularOperatorArtifactV1, StrictLearnedOperatorError> {
    Ok(fit_tabular_operator_controlled_v3(plan, control)?)
}

pub fn predict_tabular_operator_indexed_v2(
    artifact: &TabularOperatorArtifactV1,
    sensor_id: &StableId,
    action_id: &StableId,
) -> Result<TabularOperatorPredictionV1, StrictLearnedOperatorError> {
    validate_tabular_artifact(artifact)
        .map_err(|_| StrictLearnedOperatorError::NonCanonicalArtifact)?;
    let index = artifact
        .cells
        .binary_search_by(|cell| (&cell.sensor_id, &cell.action_id).cmp(&(sensor_id, action_id)))
        .map_err(|_| StrictLearnedOperatorError::UnsupportedCell)?;
    let cell = &artifact.cells[index];
    Ok(TabularOperatorPredictionV1 {
        artifact_id: artifact.artifact_id.clone(),
        sensor_id: cell.sensor_id.clone(),
        action_id: cell.action_id.clone(),
        value: cell.mean_target,
        cell_evidence_digest: cell.evidence_digest,
        learned: true,
        synthetic: true,
        authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
    })
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum StrictLearnedOperatorError {
    Learned(LearnedOperatorError),
    DuplicateEvidence,
    NonCanonicalArtifact,
    UnsupportedCell,
}

impl fmt::Display for StrictLearnedOperatorError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for StrictLearnedOperatorError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Learned(error) => Some(error),
            Self::DuplicateEvidence | Self::NonCanonicalArtifact | Self::UnsupportedCell => None,
        }
    }
}

impl From<LearnedOperatorError> for StrictLearnedOperatorError {
    fn from(value: LearnedOperatorError) -> Self {
        match value {
            LearnedOperatorError::DuplicateEvidence => Self::DuplicateEvidence,
            other => Self::Learned(other),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::FixedQ32;
    use codex_hepta_types::Generation;

    use crate::TabularOperatorSampleV1;

    fn id(value: &str) -> StableId {
        StableId::new(value.to_owned()).expect("valid test id")
    }

    fn digest(value: &str) -> Digest32 {
        Digest32::of_bytes(value.as_bytes())
    }

    fn plan() -> TabularOperatorPlanV1 {
        TabularOperatorPlanV1 {
            artifact_id: id("artifact"),
            producer_id: id("producer"),
            generation: Generation::new(/*value*/ 1).expect("valid generation"),
            objective_digest: digest("objective"),
            dataset_digest: digest("dataset"),
            sensor_core_digest: digest("sensor-core"),
            training_profile_digest: digest("profile"),
            minimum_samples_per_cell: 1,
            sensor_ids: vec![id("sensor-b"), id("sensor-a")],
            action_ids: vec![id("action-b"), id("action-a")],
            samples: vec![
                sample("s-aa", "sensor-a", "action-a", 10, "e-aa"),
                sample("s-ab", "sensor-a", "action-b", 20, "e-ab"),
                sample("s-ba", "sensor-b", "action-a", 30, "e-ba"),
                sample("s-bb", "sensor-b", "action-b", 40, "e-bb"),
            ],
        }
    }

    fn sample(
        sample_id: &str,
        sensor_id: &str,
        action_id: &str,
        value: i64,
        evidence: &str,
    ) -> TabularOperatorSampleV1 {
        TabularOperatorSampleV1 {
            sample_id: id(sample_id),
            sensor_id: id(sensor_id),
            action_id: id(action_id),
            target: FixedQ32::from_raw(value),
            evidence_digest: digest(evidence),
        }
    }

    #[test]
    fn op_05_strict_fit_rejects_relabelled_duplicate_evidence() {
        let mut duplicate = plan();
        duplicate.samples[1].evidence_digest = duplicate.samples[0].evidence_digest;
        assert_eq!(
            fit_tabular_operator_strict_v2(duplicate),
            Err(StrictLearnedOperatorError::DuplicateEvidence)
        );
    }

    #[test]
    fn op_05_controlled_fit_honors_cancellation() {
        let (control, cancellation) = crate::WorkControlV1::new(1_000, 100).unwrap();
        cancellation.cancel();
        assert!(matches!(
            fit_tabular_operator_strict_controlled_v3(plan(), &control),
            Err(StrictLearnedOperatorError::Learned(
                LearnedOperatorError::WorkControl(crate::WorkControlError::Cancelled)
            ))
        ));
    }

    #[test]
    fn op_05_cancelled_duplicate_plan_stops_at_the_original_control_boundary() {
        let mut duplicate = plan();
        duplicate.samples[1].evidence_digest = duplicate.samples[0].evidence_digest;
        let (control, cancellation) = crate::WorkControlV1::new(1_000, 100).unwrap();
        cancellation.cancel();
        assert_eq!(
            fit_tabular_operator_strict_controlled_v3(duplicate, &control),
            Err(StrictLearnedOperatorError::Learned(
                LearnedOperatorError::WorkControl(crate::WorkControlError::Cancelled)
            ))
        );
    }

    #[test]
    fn op_05_oversized_duplicate_plan_stops_at_the_original_sample_limit() {
        let mut oversized = plan();
        oversized.samples =
            vec![oversized.samples[0].clone(); crate::learned::MAX_COMPATIBILITY_SAMPLES + 1];
        assert_eq!(
            fit_tabular_operator_strict_v2(oversized),
            Err(StrictLearnedOperatorError::Learned(
                LearnedOperatorError::SampleLimit
            ))
        );
    }

    #[test]
    fn op_05_strict_wrappers_preserve_full_artifact_for_reordered_valid_inputs() {
        let original = plan();
        let expected = fit_tabular_operator(original.clone()).expect("original learner accepts");
        let mut reordered = original.clone();
        reordered.sensor_ids.reverse();
        reordered.action_ids.reverse();
        reordered.samples.rotate_left(1);

        for input in [original, reordered] {
            assert_eq!(
                fit_tabular_operator_strict_v2(input.clone()),
                Ok(expected.clone())
            );
            let (control, _cancellation) = WorkControlV1::new(
                /*max_duration_millis*/ 10_000,
                /*max_operations*/ 100,
            )
            .expect("valid live control");
            assert_eq!(
                fit_tabular_operator_strict_controlled_v3(input, &control),
                Ok(expected.clone())
            );
        }
    }

    #[test]
    fn op_05_indexed_prediction_uses_canonical_grid() {
        let artifact = fit_tabular_operator_strict_v2(plan()).expect("strict fit succeeds");
        let prediction =
            predict_tabular_operator_indexed_v2(&artifact, &id("sensor-b"), &id("action-a"))
                .expect("supported cell");
        assert_eq!(prediction.value, FixedQ32::from_raw(30));
        assert!(prediction.synthetic);
        assert!(!prediction.authority.grants_any());
    }
}
