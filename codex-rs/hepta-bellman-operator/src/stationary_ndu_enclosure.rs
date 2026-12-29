//! Complete finite-model residual bounds from outward action-backup enclosures.
//! Statistical, learned-model, encoder and continuous-time errors are separate.
use super::FrozenMomentNduModelV1;
use super::StationaryNduError;
use crate::MomentContinuationAtomV1;
use crate::MomentNduEnclosureV1;
use crate::MomentNduProfileV1;
use crate::WorkControlV1;
use crate::moment_ndu;
use crate::moment_ndu_enclosure;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

/// All bounds concern the exact real Bellman model represented by input floats
/// and rational counts. The selected policy may be arbitrarily suboptimal.
#[derive(Clone, Debug, PartialEq)]
pub struct StationaryNduEnclosureV1 {
    pub model_digest: Digest32,
    pub anchor_digest: Digest32,
    pub values_f64: Vec<f64>,
    pub action_indices: Vec<usize>,
    pub action_enclosures: Vec<Vec<MomentNduEnclosureV1>>,
    pub bellman_intervals_f64: Vec<[f64; 2]>,
    pub policy_intervals_f64: Vec<[f64; 2]>,
    pub contraction_upper_f64: f64,
    pub bellman_residual_upper_f64: f64,
    pub policy_residual_upper_f64: f64,
    pub greedy_gap_upper_f64: f64,
    pub value_error_upper_f64: f64,
    pub policy_loss_upper_f64: f64,
    pub optimal_value_intervals_f64: Vec<[f64; 2]>,
    pub completed_operations: u64,
    pub authority: AuthorityPosture,
}

fn upper_distance(value: f64, interval: [f64; 2]) -> f64 {
    (value - interval[0])
        .abs()
        .next_up()
        .max((value - interval[1]).abs().next_up())
}

/// Independently bound an anchor value vector and a supplied legal policy.
/// Every point backup and outward enclosure shares one cumulative work counter.
/// Requires the binary64 execution assumptions of MomentNduEnclosureV1.
pub fn enclose_stationary_moment_ndu_controlled_v1(
    model: &FrozenMomentNduModelV1,
    values: &[f64],
    policy: &[usize],
    control: &WorkControlV1,
) -> Result<StationaryNduEnclosureV1, StationaryNduError> {
    let mut completed = 0;
    moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
    let validated = MomentNduProfileV1::new_monotone_range_v2(model.profile.parameters)
        .map_err(StationaryNduError::Backup)?;
    let bound = model.profile.parameters.bound;
    if bound > 4.0 || values.len() != model.states.len() || policy.len() != values.len() {
        return Err(StationaryNduError::InvalidOptions);
    }
    if values
        .iter()
        .any(|value| !value.is_finite() || *value < -bound || *value > 0.0)
        || policy
            .iter()
            .zip(&model.states)
            .any(|(action, actions)| *action >= actions.len())
    {
        return Err(StationaryNduError::InvalidOptions);
    }
    let mut anchor = b"hepta.stationary-ndu-enclosure.anchor.v1".to_vec();
    anchor.extend_from_slice(model.digest.as_array());
    for (value, action) in values.iter().zip(policy) {
        anchor.extend_from_slice(&value.to_bits().to_be_bytes());
        anchor.extend_from_slice(&(*action as u64).to_be_bytes());
    }
    let mut all_enclosures = Vec::with_capacity(values.len());
    let mut bellman_intervals = Vec::with_capacity(values.len());
    let mut policy_intervals = Vec::with_capacity(values.len());
    let (mut residual, mut policy_residual, mut gap) = (0.0_f64, 0.0_f64, 0.0_f64);
    for (state, actions) in model.states.iter().enumerate() {
        let mut rows = Vec::with_capacity(actions.len());
        let mut bellman = [f64::NEG_INFINITY; 2];
        for action in actions {
            let atoms: Vec<_> = action
                .transitions
                .iter()
                .map(|atom| MomentContinuationAtomV1 {
                    count: atom.count,
                    value: values[atom.next_state],
                })
                .collect();
            let estimate = moment_ndu::evaluate(
                &model.profile,
                &atoms,
                action.reward,
                control,
                &mut completed,
            )
            .map_err(StationaryNduError::Backup)?;
            let enclosure = moment_ndu_enclosure::enclose(
                &model.profile,
                &atoms,
                action.reward,
                estimate.value_f64,
                control,
                &mut completed,
            )
            .map_err(StationaryNduError::Backup)?;
            bellman[0] = bellman[0].max(enclosure.root_interval_f64[0]);
            bellman[1] = bellman[1].max(enclosure.root_interval_f64[1]);
            rows.push(enclosure);
        }
        let selected = rows[policy[state]].root_interval_f64;
        residual = residual.max(upper_distance(values[state], bellman));
        policy_residual = policy_residual.max(upper_distance(values[state], selected));
        gap = gap.max((bellman[1] - selected[0]).next_up().max(0.0));
        bellman_intervals.push(bellman);
        policy_intervals.push(selected);
        all_enclosures.push(rows);
        moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
    }
    let c = validated.contraction_f64();
    let denominator = (1.0 - c).next_down();
    if denominator <= 0.0 || !denominator.is_finite() {
        return Err(StationaryNduError::InvalidOptions);
    }
    let value_error = (residual / denominator).next_up().min(bound);
    // Two independently valid policy bounds; every nonnegative operation rounds outward.
    let twice_c_residual = ((2.0 * c).next_up() * residual).next_up();
    let first = ((twice_c_residual + gap).next_up() / denominator).next_up();
    let coupled_residual = (residual + policy_residual).next_up();
    let second = (((c * coupled_residual).next_up() / denominator).next_up() + gap).next_up();
    let policy_loss = first.min(second).min(bound);
    if !value_error.is_finite() || !policy_loss.is_finite() {
        return Err(StationaryNduError::InvalidOptions);
    }
    let optimal_intervals = values
        .iter()
        .map(|value| {
            [
                (value - value_error).next_down().max(-bound),
                (value + value_error).next_up().min(0.0),
            ]
        })
        .collect();
    moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
    Ok(StationaryNduEnclosureV1 {
        model_digest: model.digest,
        anchor_digest: Digest32::of_bytes(&anchor),
        values_f64: values.to_vec(),
        action_indices: policy.to_vec(),
        action_enclosures: all_enclosures,
        bellman_intervals_f64: bellman_intervals,
        policy_intervals_f64: policy_intervals,
        contraction_upper_f64: c,
        bellman_residual_upper_f64: residual,
        policy_residual_upper_f64: policy_residual,
        greedy_gap_upper_f64: gap,
        value_error_upper_f64: value_error,
        policy_loss_upper_f64: policy_loss,
        optimal_value_intervals_f64: optimal_intervals,
        completed_operations: completed,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "stationary_ndu_enclosure_tests.rs"]
mod tests;
