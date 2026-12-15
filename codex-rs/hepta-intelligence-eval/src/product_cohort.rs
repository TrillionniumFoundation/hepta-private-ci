//! Bind the final product fold's declared marginal lineage sets to released data.
//!
//! This is a membership commitment, not an authentication of row identities,
//! outcomes, joint lineage relations, or statistical independence.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CrossFoldPartitionV1;
use crate::EvaluationClosureError;
use crate::ProductEvaluationError;
use crate::closure::MAX_FOLDS;
use crate::closure::MAX_LINEAGE_IDS;
use crate::push_id;

pub(super) fn cohort_digest(mut groups: [Vec<&StableId>; 6]) -> Digest32 {
    let mut bytes = b"hepta.intelligence-eval.final-cohort.v1".to_vec();
    for group in &mut groups {
        group.sort_unstable();
        group.dedup();
        bytes.extend_from_slice(&(group.len() as u64).to_be_bytes());
        for value in group {
            push_id(&mut bytes, value);
        }
    }
    Digest32::of_bytes(&bytes)
}

/// Validate the declared final fold before deriving its marginal membership
/// commitment. Both independent policy comparison and execution use these same
/// declarations; neither path derives replacement membership from outcomes.
pub(super) fn declared_cohort_digest(
    folds: &[CrossFoldPartitionV1],
    final_holdout_window_id: &StableId,
) -> Result<Digest32, ProductEvaluationError> {
    if !(2..=MAX_FOLDS).contains(&folds.len()) {
        return Err(EvaluationClosureError::FoldLimit.into());
    }
    if folds
        .iter()
        .any(|fold| fold.holdout_windows.len() > MAX_LINEAGE_IDS)
    {
        return Err(EvaluationClosureError::FoldLineageLimit.into());
    }
    let final_fold = folds
        .iter()
        .find(|fold| fold.holdout_windows.contains(final_holdout_window_id))
        .ok_or(ProductEvaluationError::Binding("final holdout cohort"))?;
    // This product adapter releases one final window; other folds remain in the
    // generic cross-fold contract and are not silently pooled into this cohort.
    if final_fold.holdout_windows.len() != 1 {
        return Err(ProductEvaluationError::Binding(
            "final holdout cohort window",
        ));
    }
    let groups = [
        &final_fold.training_principals,
        &final_fold.training_episodes,
        &final_fold.training_windows,
        &final_fold.holdout_principals,
        &final_fold.holdout_episodes,
        &final_fold.holdout_windows,
    ];
    if groups
        .iter()
        .any(|group| group.is_empty() || group.len() > MAX_LINEAGE_IDS)
    {
        return Err(EvaluationClosureError::FoldLineageLimit.into());
    }
    Ok(cohort_digest(groups.map(|group| group.iter().collect())))
}
