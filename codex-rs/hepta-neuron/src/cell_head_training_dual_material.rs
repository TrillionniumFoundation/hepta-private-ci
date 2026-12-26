//! Canonical new-profile observations, never a deserializer for live batches.

use super::CellHeadTrainingErrorV1 as E;
use super::CellHeadTrainingInputsV1;
use crate::CellActionHeadBindingV1;
use crate::CellHeadActionOnlyDualBudgetV1;
use crate::CellHeadActionOnlyDualPlanV1;
use crate::CellHeadDualGapThresholdV1;
use crate::CellHeadDualUpdatePlanV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::cell_head_update::dual::PlanWire;
use codex_hepta_types::Digest32;
use std::collections::BTreeSet;

type Hash = [u8; 32];
pub(super) type TrainingRow = (Hash, Hash, Hash, u64, Hash, Hash, Vec<i64>, Vec<i64>);
type RetentionRow = (Hash, Hash, Hash, [u64; 2], Hash, Hash, Vec<i64>, Vec<i64>);
type Material = (
    String,
    Hash,
    Hash,
    Hash,
    Hash,
    Hash,
    Hash,
    PlanWire,
    Vec<TrainingRow>,
    Vec<RetentionRow>,
);

pub(super) struct CheckedDualMaterial {
    pub plan: CellHeadDualUpdatePlanV1,
    pub training: Vec<TrainingRow>,
    pub retention_rows: usize,
}

/// Exact canonical protocol prefix only. Unknown/alternate encodings go to the
/// existing strict legacy parser and refuse; this is not source authentication.
pub(super) fn is_dual(i: &CellHeadTrainingInputsV1) -> bool {
    i.dataset_observations
        .starts_with(b"[\"hepta.cell.action-only-dual-exact-gap.update-dataset.v1\",")
}

fn plan_from_wire(w: PlanWire) -> Result<CellHeadDualUpdatePlanV1, E> {
    let (l, (m, e), delta, b, verification, error, output_delta) = w;
    Ok(CellHeadDualUpdatePlanV1 {
        numerical: CellHeadActionOnlyDualPlanV1 {
            ridge_q24: l,
            maximum_gap: CellHeadDualGapThresholdV1::from_canonical(m, e)
                .map_err(|_| E::ContextMismatch)?,
            maximum_parameter_delta_q24: delta,
            budget: CellHeadActionOnlyDualBudgetV1 {
                maximum_fp_proposal_products: b[0],
                maximum_statistics_products: b[1],
                maximum_certificate_products: b[2],
                maximum_bound_squares: b[3],
                maximum_numerical_payload_bytes: b[4],
            },
        },
        maximum_completion_verification_products: verification,
        maximum_retention_error_increase_q48: error,
        maximum_retention_output_delta_q24: output_delta,
    })
}

pub(super) fn validate(i: &CellHeadTrainingInputsV1) -> Result<CheckedDualMaterial, E> {
    let bytes = &i.dataset_observations;
    if bytes.is_empty() || bytes.len() > 1_048_576 {
        return Err(E::CapacityExceeded);
    }
    let material: Material = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if serde_json::to_vec(&material).map_err(|_| E::JournalCorrupt)? != *bytes {
        return Err(E::JournalCorrupt);
    }
    let (
        domain,
        context,
        parent,
        scope,
        frontier,
        source_receipt,
        credit,
        wire,
        training,
        retention,
    ) = material;
    let r = &i.request;
    let head = i.parent.head();
    if domain != crate::CELL_HEAD_ACTION_ONLY_DUAL_DATASET_V1
        || i.binding.input_recipe().map_err(|_| E::ContextMismatch)?
            != CellActionHeadBindingV1::NUMERICAL_INPUT_RECIPE_V1
        || context != r.base_bundle_digest.into_array()
        || parent != i.binding.spec.artifact_digest.into_array()
        || scope != r.scope.digest().into_array()
        || frontier != r.source_frontier.into_array()
        || credit != r.credit_profile_digest.into_array()
        || source_receipt == [0; 32]
        || !(1..=31).contains(&training.len())
        || !(1..=256).contains(&retention.len())
    {
        return Err(E::ContextMismatch);
    }
    let plan = plan_from_wire(wire)?;
    let cost = plan.cost(training.len(), head.input_width(), head.action_width())?;
    let (steps, payload) = crate::cell_head_update::dual::owner_bounds(
        cost,
        retention.len(),
        head.input_width(),
        head.action_width(),
    );
    if steps > r.budget.maximum_steps || payload > r.budget.maximum_working_bytes {
        return Err(E::CapacityExceeded);
    }
    let mut ids = BTreeSet::new();
    let mut inputs = BTreeSet::new();
    let mut row = |id: Hash,
                   source: Hash,
                   encoder: Hash,
                   input: Hash,
                   feature: Hash,
                   values: &[i64],
                   targets: &[i64],
                   is_retention: bool|
     -> Result<(), E> {
        let new_input = inputs.insert(input);
        if id == [0; 32]
            || source == [0; 32]
            || input == [0; 32]
            || !ids.insert(id)
            || (is_retention && !new_input)
            || encoder != head.encoder_digest().into_array()
            || values.len() != head.input_width()
            || values
                .iter()
                .any(|v| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(v))
            || Digest32::from_array(feature) != canonical_shared_encoder_feature_digest_v1(values)
            || targets.len() != head.action_width()
            || targets.iter().filter(|v| **v == 1 << 24).count() != 1
            || targets.iter().any(|v| *v != 0 && *v != 1 << 24)
        {
            return Err(E::ContextMismatch);
        }
        Ok(())
    };
    for (id, source, encoder, generation, input, feature, values, targets) in &training {
        if *generation != r.from_generation.get() {
            return Err(E::ContextMismatch);
        }
        row(
            *id, *source, *encoder, *input, *feature, values, targets, /*is_retention*/ false,
        )?;
    }
    for (id, source, encoder, generations, input, feature, values, targets) in &retention {
        if *generations != [r.from_generation.get(), r.candidate_generation.get()] {
            return Err(E::ContextMismatch);
        }
        row(
            *id, *source, *encoder, *input, *feature, values, targets, /*is_retention*/ true,
        )?;
    }
    Ok(CheckedDualMaterial {
        plan,
        training,
        retention_rows: retention.len(),
    })
}
