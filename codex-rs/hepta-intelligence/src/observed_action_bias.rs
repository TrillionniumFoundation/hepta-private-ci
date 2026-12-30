//! Exact constant-state fitting from selected-action observations only.
//!
//! Numerical rows confer no source authority. The owner adapter supplies and
//! revalidates their ledger provenance. Other actions receive no invented target.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::analyze_cell_head_pair_v1;
use codex_hepta_plasticity::ParameterDeltaV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::CellHeadCandidateV1;
use crate::CellHeadCoordinateRequestV1;
use crate::CellHeadParameterAddressV1;
use crate::CellHeadParameterEditV1;
use crate::CellHeadRowV1;
use crate::materialize_cell_head_candidate_v1;

/// A provided terminal observation, without an authentication assertion.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ObservedActionTargetV1 {
    pub sample_id: StableId,
    pub action_id: StableId,
    pub target: FixedQ32,
    pub evidence_digest: Digest32,
}

/// Immutable ordered numeric payload; unobserved actions have no target.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ObservedActionRowsV1 {
    rows: Vec<ObservedActionTargetV1>,
    bytes: Vec<u8>,
    digest: Digest32,
}

impl ObservedActionRowsV1 {
    pub fn new(
        unit_profile_digest: Digest32,
        rows: Vec<ObservedActionTargetV1>,
    ) -> Result<Self, ObservedActionBiasErrorV1> {
        if unit_profile_digest.is_zero() || !(1..=4096).contains(&rows.len()) {
            return Err(ObservedActionBiasErrorV1::InvalidRows);
        }
        let mut bytes = b"hepta.selected-action.observed-q32-rows.v1\0".to_vec();
        bytes.extend_from_slice(unit_profile_digest.as_array());
        bytes.extend_from_slice(&(rows.len() as u64).to_be_bytes());
        let mut samples = BTreeSet::new();
        for row in &rows {
            if row.evidence_digest.is_zero() || !samples.insert(&row.sample_id) {
                return Err(ObservedActionBiasErrorV1::InvalidRows);
            }
            for id in [&row.sample_id, &row.action_id] {
                bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
                bytes.extend_from_slice(id.as_str().as_bytes());
            }
            bytes.extend_from_slice(&row.target.raw().to_be_bytes());
            bytes.extend_from_slice(row.evidence_digest.as_array());
        }
        let digest = Digest32::of_bytes(&bytes);
        Ok(Self {
            rows,
            bytes,
            digest,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    pub fn encoded_size_bytes(&self) -> u64 {
        self.bytes.len() as u64
    }

    pub fn observations(&self) -> &[ObservedActionTargetV1] {
        &self.rows
    }
}

/// Exact losses on supplied observations, not independent task evaluation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ObservedActionBiasProposalV1 {
    pub rows_digest: Digest32,
    pub sample_count: usize,
    pub base_loss_q48: u128,
    pub candidate_loss_q48: u128,
    pub step_q24: i64,
    candidate: Option<CellHeadCandidateV1>,
}

impl ObservedActionBiasProposalV1 {
    pub fn candidate(&self) -> Option<&CellHeadCandidateV1> {
        self.candidate.as_ref()
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ObservedActionBiasErrorV1 {
    InvalidRows,
    InvalidRequest,
    ActionMismatch,
    NonConstantAction,
    NonExactTarget,
    TargetOutOfRange,
    NoFeasibleStep,
    Arithmetic,
    Materialization,
    OutputBound,
    WorkStopped,
}

impl fmt::Display for ObservedActionBiasErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for ObservedActionBiasErrorV1 {}

/// Minimize actual constant action-row squared loss over legal Q24 steps.
///
/// Targets require exact Q32-to-Q24 conversion. Ties prefer zero, then smaller
/// magnitude, then smaller signed step. The selected row's weights must all be
/// zero: its bias is its actual output for every legal feature vector. The
/// callback is checked during both observation passes and around materialization.
pub fn propose_observed_action_bias_v1(
    base: &CellHeadV1,
    rows: &ObservedActionRowsV1,
    request: &CellHeadCoordinateRequestV1,
    checkpoint: &mut impl FnMut() -> Result<(), ObservedActionBiasErrorV1>,
) -> Result<ObservedActionBiasProposalV1, ObservedActionBiasErrorV1> {
    use ObservedActionBiasErrorV1 as E;
    checkpoint()?;
    let action = match request.address {
        CellHeadParameterAddressV1::Bias {
            row: CellHeadRowV1::Action(index),
        } if index < base.action_width() => index,
        _ => return Err(E::InvalidRequest),
    };
    if request.expected_base_head_digest != base.head_digest()
        || base.generation().next().ok() != Some(request.candidate_generation)
        || request.evidence_digest.is_zero()
        || request.lower_bound > request.upper_bound
    {
        return Err(E::InvalidRequest);
    }
    let selected_weights =
        &base.weights_q24()[action * base.input_width()..(action + 1) * base.input_width()];
    if selected_weights.iter().any(|weight| *weight != 0) {
        return Err(E::NonConstantAction);
    }
    if !analyze_cell_head_pair_v1(base, base)
        .map_err(|_| E::OutputBound)?
        .base_outputs_in_range()
    {
        return Err(E::OutputBound);
    }
    let old = i128::from(base.bias_q24()[action]);
    let mut sum = 0_i128;
    let mut old_loss = 0_u128;
    for row in rows.observations() {
        checkpoint()?;
        if row.action_id != request.action_id {
            return Err(E::ActionMismatch);
        }
        if row.target.raw() % 256 != 0 {
            return Err(E::NonExactTarget);
        }
        let target = row.target.raw() / 256;
        if !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(&target) {
            return Err(E::TargetOutOfRange);
        }
        sum += i128::from(target);
        old_loss += (i128::from(target) - old).unsigned_abs().pow(2);
    }
    let count = rows.observations().len() as i128;
    let residual = sum - count * old;
    let q32_lower = i128::from(request.lower_bound.raw());
    let limit = i128::from(MAX_CELL_HEAD_Q24_V1);
    let lower = (-limit - old)
        .max(-i128::from(request.output_difference_budget_q24))
        .max(q32_lower.div_euclid(256) + i128::from(q32_lower.rem_euclid(256) != 0));
    let upper = (limit - old)
        .min(i128::from(request.output_difference_budget_q24))
        .min(i128::from(request.upper_bound.raw()).div_euclid(256));
    if lower > upper {
        return Err(E::NoFeasibleStep);
    }
    let floor = residual.div_euclid(count);
    let mut best = None;
    for step in [floor.clamp(lower, upper), (floor + 1).clamp(lower, upper)] {
        let change = count * step * step - 2 * residual * step;
        let rank = (change, step.abs(), step);
        if best.is_none_or(|previous| rank < previous) {
            best = Some(rank);
        }
    }
    let (change, _, step) = best.ok_or(E::Arithmetic)?;
    let mut proposal = ObservedActionBiasProposalV1 {
        rows_digest: rows.digest(),
        sample_count: rows.observations().len(),
        base_loss_q48: old_loss,
        candidate_loss_q48: old_loss,
        step_q24: 0,
        candidate: None,
    };
    if step == 0 || change >= 0 {
        return Ok(proposal);
    }
    let step = i64::try_from(step).map_err(|_| E::Arithmetic)?;
    let mut candidate_loss = 0_u128;
    for row in rows.observations() {
        checkpoint()?;
        let error = i128::from(row.target.raw() / 256) - old - i128::from(step);
        candidate_loss += error.unsigned_abs().pow(2);
    }
    if candidate_loss >= old_loss {
        return Err(E::Arithmetic);
    }
    checkpoint()?;
    let candidate = materialize_cell_head_candidate_v1(
        base,
        base.head_digest(),
        request.candidate_generation,
        &[CellHeadParameterEditV1 {
            address: request.address,
            delta: ParameterDeltaV2 {
                layer_id: request.layer_id.clone(),
                parameter_id: request.parameter_id.clone(),
                delta: FixedQ32::from_raw(step.checked_mul(256).ok_or(E::Arithmetic)?),
                lower_bound: request.lower_bound,
                upper_bound: request.upper_bound,
                evidence_digest: request.evidence_digest,
            },
        }],
    )
    .map_err(|_| E::Materialization)?;
    let bounds = analyze_cell_head_pair_v1(base, candidate.head()).map_err(|_| E::OutputBound)?;
    if !bounds.candidate_outputs_in_range()
        || bounds.action_rows()[action].absolute_difference_bound_q24
            > request.output_difference_budget_q24
    {
        return Err(E::OutputBound);
    }
    checkpoint()?;
    proposal.candidate_loss_q48 = candidate_loss;
    proposal.step_q24 = step;
    proposal.candidate = Some(candidate);
    Ok(proposal)
}

#[cfg(test)]
#[path = "observed_action_bias_tests.rs"]
mod tests;
