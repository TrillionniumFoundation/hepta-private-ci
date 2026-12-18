//! Private loop progress for observed owner fits; not a grant or cost estimate.

use crate::TabularOperatorArtifactV1;
use crate::TabularOperatorPlanV1;
use crate::LearnedOperatorError;
use crate::WorkControlV1;

#[derive(Default)]
pub(crate) struct TabularFitProgressV1 {
    pub(crate) completed_sample_units: u64,
    pub(crate) completed_cell_units: u64,
}

pub(crate) fn fit_tracked(
    plan: TabularOperatorPlanV1,
    control: &WorkControlV1,
    progress: &mut TabularFitProgressV1,
) -> Result<TabularOperatorArtifactV1, LearnedOperatorError> {
    *progress = TabularFitProgressV1::default();
    super::fit_tabular_operator_inner(
        plan,
        Some(control),
        super::MAX_QUALIFIED_SAMPLES,
        Some(progress),
    )
}
