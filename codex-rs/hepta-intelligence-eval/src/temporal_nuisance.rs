//! Explicit estimand binding for fitted DR nuisance routes. DatasetIndependent
//! IPS is deliberately absent; it requires its own schema and assumptions.
use codex_hepta_types::Digest32;

use crate::DoublyRobustPolicySourceV1;
use crate::DoublyRobustStructuralZeroV1;
use crate::HeldOutTarget;
use crate::OpeRow;
use crate::OutcomeTrainingSample;
use crate::ProductEvaluationError;
use crate::TemporalEvaluationPlan;
use crate::TemporalFoldError;
use crate::TemporalFoldPlan;
use crate::TemporalFoldReceipt;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum EvaluationPolicySideV1 {
    Baseline,
    Candidate,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum TemporalNuisanceContractV1 {
    TrainedDoublyRobustV1,
    DoublyRobustStructuralZeroV1 {
        source: DoublyRobustStructuralZeroV1,
        side: EvaluationPolicySideV1,
    },
}

impl TemporalNuisanceContractV1 {
    pub(crate) fn bind_plan(&self, bytes: &mut Vec<u8>) {
        match self {
            Self::TrainedDoublyRobustV1 => {}
            Self::DoublyRobustStructuralZeroV1 { source, side } => {
                bytes.extend_from_slice(b"\0DoublyRobustStructuralZeroV1");
                bytes.extend_from_slice(source.source_digest().as_array());
                bytes.push(match side {
                    EvaluationPolicySideV1::Baseline => 0,
                    EvaluationPolicySideV1::Candidate => 1,
                });
            }
        }
    }

    pub(crate) fn fit(
        &self,
        plan: &TemporalFoldPlan,
        training: &[OutcomeTrainingSample],
        targets: &[HeldOutTarget],
        observations: &[OpeRow],
        current_sources: &[DoublyRobustPolicySourceV1],
    ) -> Result<TemporalFoldReceipt, TemporalFoldError> {
        match self {
            Self::TrainedDoublyRobustV1 => {
                if !current_sources.is_empty() {
                    return Err(TemporalFoldError::StructuralZeroSource);
                }
                crate::fit_temporal_fold(plan, training, targets)
            }
            Self::DoublyRobustStructuralZeroV1 { source, side } => {
                source.bind_observations(*side, observations)?;
                source.fit(plan, training, targets, current_sources)
            }
        }
    }

    pub(crate) fn paired_source(&self, side: EvaluationPolicySideV1) -> Option<Digest32> {
        match self {
            Self::DoublyRobustStructuralZeroV1 {
                source,
                side: actual,
            } if *actual == side => Some(source.source_digest()),
            Self::TrainedDoublyRobustV1 | Self::DoublyRobustStructuralZeroV1 { .. } => None,
        }
    }
}

pub(crate) fn validate_nuisance_pair(
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
) -> Result<(), ProductEvaluationError> {
    use crate::EvaluationPolicySideV1;
    use crate::TemporalNuisanceContractV1;
    if matches!(
        (&candidate.nuisance, &baseline.nuisance),
        (
            TemporalNuisanceContractV1::TrainedDoublyRobustV1,
            TemporalNuisanceContractV1::TrainedDoublyRobustV1
        )
    ) {
        return Ok(());
    }
    match (
        candidate
            .nuisance
            .paired_source(EvaluationPolicySideV1::Candidate),
        baseline
            .nuisance
            .paired_source(EvaluationPolicySideV1::Baseline),
    ) {
        (Some(a), Some(b)) if a == b => Ok(()),
        _ => Err(ProductEvaluationError::Binding("DR nuisance source pair")),
    }
}
