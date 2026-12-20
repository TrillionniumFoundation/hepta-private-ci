//! Empirical joint outcome/next-state predictions for nonlinear continuation.
//!
//! Each retained row has exact mass `1 / probability_denominator`. Keeping the
//! pair is necessary when a continuation or utility is nonlinear: a mean
//! outcome and a next-state marginal do not determine their joint expectation.
//! These are bounded synthetic predictions, without online selection authority.

use std::ops::Range;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::WorkControlV1;
use crate::WorldModelError;
use crate::WorldModelSampleV1;
use crate::fit_transition_model_controlled_v3;

#[derive(Clone, Debug, Eq, PartialEq)]
struct JointCell {
    state_id: StableId,
    action_id: StableId,
    rows: Range<usize>,
}

/// Immutable fitted empirical law, constructed from a verified dataset input.
///
/// The dataset wrapper establishes frozen evidence-set membership. The caller
/// remains responsible for deriving state and outcome fields from those records.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointWorldModelV1 {
    model_id: StableId,
    dataset_digest: Digest32,
    model_digest: Digest32,
    samples: Vec<WorldModelSampleV1>,
    cells: Vec<JointCell>,
}

/// Borrowed joint rows for one supported state/action pair.
///
/// Every sample has numerator one and the shared exact denominator below;
/// no Q32 probability rounding or independent re-pairing is applied. Sample
/// order is canonical by sample ID within each state/action cell.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointWorldModelPredictionV1<'a> {
    pub model_id: &'a StableId,
    pub dataset_digest: Digest32,
    pub model_digest: Digest32,
    pub state_id: &'a StableId,
    pub action_id: &'a StableId,
    pub samples: &'a [WorldModelSampleV1],
    pub probability_denominator: u32,
    pub synthetic: bool,
    pub authority: AuthorityPosture,
}

pub(crate) fn fit_joint_transition_model_v1(
    model_id: StableId,
    dataset_digest: Digest32,
    mut samples: Vec<WorldModelSampleV1>,
    control: &WorkControlV1,
) -> Result<JointWorldModelV1, WorldModelError> {
    control.checkpoint(/*completed_operations*/ 0)?;
    if samples.len() > crate::world_model::MAX_COMPATIBILITY_SAMPLES {
        return Err(WorldModelError::SampleLimit);
    }
    // Reuse the existing complete row validation and its identity binding. Its
    // digest already commits to the original outcome/next-state pairs, even
    // though its numerical prediction surface exposes only marginal statistics.
    let marginal = fit_transition_model_controlled_v3(
        model_id.clone(),
        dataset_digest,
        samples.clone(),
        control,
    )?;
    let base_operations = u64::try_from(samples.len() + marginal.estimates.len())
        .map_err(|_| WorldModelError::Arithmetic)?;
    control.checkpoint(base_operations)?;
    samples.sort_by(|left, right| {
        (&left.state_id, &left.action_id, &left.sample_id).cmp(&(
            &right.state_id,
            &right.action_id,
            &right.sample_id,
        ))
    });
    control.checkpoint(base_operations)?;

    let mut cells: Vec<JointCell> = Vec::with_capacity(marginal.estimates.len());
    for (index, sample) in samples.iter().enumerate() {
        if index % 256 == 0 {
            control.checkpoint(base_operations + index as u64)?;
        }
        match cells.last_mut() {
            Some(cell)
                if cell.state_id == sample.state_id && cell.action_id == sample.action_id =>
            {
                cell.rows.end = index + 1;
            }
            Some(_) | None => cells.push(JointCell {
                state_id: sample.state_id.clone(),
                action_id: sample.action_id.clone(),
                rows: index..index + 1,
            }),
        }
    }
    let mut bytes = b"hepta.bellman-operator.joint-empirical-world-model.v1".to_vec();
    bytes.extend_from_slice(marginal.model_digest.as_array());
    let model_digest = Digest32::of_bytes(&bytes);
    // Work units extend the marginal fit's n+g units by n retained joint rows.
    // This counter is not a CPU instruction count; deadlines cover all phases.
    control.checkpoint(base_operations + samples.len() as u64)?;
    Ok(JointWorldModelV1 {
        model_id,
        dataset_digest,
        model_digest,
        samples,
        cells,
    })
}

/// Return the exact empirical conditional law, or abstain on unsupported input.
pub fn predict_joint_transition_v1<'a>(
    model: &'a JointWorldModelV1,
    state_id: &StableId,
    action_id: &StableId,
) -> Result<JointWorldModelPredictionV1<'a>, WorldModelError> {
    let index = model
        .cells
        .binary_search_by(|cell| (&cell.state_id, &cell.action_id).cmp(&(state_id, action_id)))
        .map_err(|_| WorldModelError::UnsupportedStateAction)?;
    let cell = &model.cells[index];
    let samples = &model.samples[cell.rows.clone()];
    Ok(JointWorldModelPredictionV1 {
        model_id: &model.model_id,
        dataset_digest: model.dataset_digest,
        model_digest: model.model_digest,
        state_id: &cell.state_id,
        action_id: &cell.action_id,
        probability_denominator: u32::try_from(samples.len())
            .map_err(|_| WorldModelError::Arithmetic)?,
        samples,
        synthetic: true,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "joint_world_model_tests.rs"]
mod tests;
