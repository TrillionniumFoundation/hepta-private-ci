//! Private arithmetic verification of retained observations, never live batches.
//! No statistics object, learner, fit or authorization is returned from cold data.

use super::RowIdentity;
use super::core::MomentView;
use super::core::StatisticsObjective;
use crate::CellActionHeadBindingV1;
use crate::CellActionHeadTrainingSpecV1;
use crate::CellHeadArtifactV1;
use crate::CellHeadRidgeError as E;
use crate::CellHeadRidgeGapUpperBoundV1;
use crate::CellScopeV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::cell_head_ridge::TargetChannels;
use codex_hepta_types::Digest32;

pub(crate) struct HistoricalDualRow<'a> {
    pub row: Digest32,
    pub source: Digest32,
    pub input: Digest32,
    pub feature: Digest32,
    pub values: &'a [i64],
    pub targets: &'a [i64],
}

/// Historical scalar evidence only. Exact rows are checked before moment arrays;
/// the original residual kernel and digest domain then check the proposed head.
/// This does not construct the live ActionOnlyStatistics or SharedFeatureBatch.
pub(crate) fn verify_dual_history(
    binding: &CellActionHeadBindingV1,
    supervision: &CellActionHeadTrainingSpecV1,
    scope: &CellScopeV1,
    parent: &CellHeadArtifactV1,
    rows: &[HistoricalDualRow<'_>],
    candidate: &CellHeadArtifactV1,
    ridge_q24: u64,
) -> Result<(Digest32, CellHeadRidgeGapUpperBoundV1, u64, u64), E> {
    let h = parent.head();
    crate::CellHeadActionOnlyDualCostV1::for_shape(rows.len(), h.input_width(), h.action_width())?;
    if scope.principal_digest.is_zero()
        || binding.input_recipe().map_err(|_| E::Binding)?
            != CellActionHeadBindingV1::NUMERICAL_INPUT_RECIPE_V1
    {
        return Err(E::Binding);
    }
    let context = supervision
        .context_digest(binding, scope, parent, TargetChannels::ActionOnlyOneHot)
        .map_err(|_| E::Binding)?;
    for (index, r) in rows.iter().enumerate() {
        if [r.row, r.source, r.input]
            .into_iter()
            .any(Digest32::is_zero)
            || rows[..index].iter().any(|old| old.row == r.row)
            || r.values.len() != h.input_width()
            || r.values
                .iter()
                .any(|v| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(v))
            || r.feature != canonical_shared_encoder_feature_digest_v1(r.values)
            || !TargetChannels::ActionOnlyOneHot.accepts(h.action_width(), r.targets)
        {
            return Err(E::Samples);
        }
    }
    let p = h.input_width() + 1;
    let k = h.action_width();
    let mut gram = vec![0_i128; p * p];
    let mut rhs = vec![0_i128; k * p];
    let mut identities = Vec::with_capacity(rows.len());
    for r in rows {
        let z: Vec<i128> = r
            .values
            .iter()
            .copied()
            .map(i128::from)
            .chain(std::iter::once(super::Q))
            .collect();
        // Same full S/T formation and units as the live private statistics.
        for i in 0..p {
            for j in 0..p {
                gram[i * p + j] += z[i] * z[j];
            }
        }
        for (output, target) in r.targets.iter().enumerate() {
            for j in 0..p {
                rhs[output * p + j] += i128::from(*target) * z[j];
            }
        }
        let targets: Vec<u8> = r.targets.iter().flat_map(|v| v.to_be_bytes()).collect();
        identities.push(RowIdentity {
            row_id: r.row,
            input_digest: r.input,
            content_digest: Digest32::of_parts(&[
                super::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1.as_bytes(),
                r.row.as_array(),
                r.source.as_array(),
                r.input.as_array(),
                r.feature.as_array(),
                &(r.targets.len() as u64).to_be_bytes(),
                &targets,
            ]),
        });
    }
    identities.sort_by_key(|r| r.row_id.into_array());
    let moments = MomentView {
        parent: h,
        rows: &identities,
        gram_q48: &gram,
        rhs_q48: &rhs,
        objective: StatisticsObjective::ActionOnlyOneHot {
            context_digest: context,
        },
    };
    let checked = super::certificate::residual_gap_bound(moments, candidate, ridge_q24)?;
    Ok((
        moments.digest(),
        checked.gap_upper_bound,
        checked.residual_product_count,
        checked.bound_square_count,
    ))
}
