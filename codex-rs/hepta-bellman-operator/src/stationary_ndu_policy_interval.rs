//! Known finite-model policy evaluation and guarded improvement; no activation.
use super::FrozenMomentNduModelV1;
use super::StationaryNduError;
use crate::MomentContinuationAtomV1;
use crate::MomentNduProfileV1;
use crate::WorkControlV1;
use crate::moment_ndu;
use crate::moment_ndu_enclosure;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct StationaryPolicyIntervalOptionsV1 {
    pub maximum_sweeps: u32,
    pub target_width: f64,
    pub minimum_advantage: f64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StationaryPolicyIntervalStatusV1 {
    TargetWidthReached,
    EndpointStagnation,
    SweepLimitReached,
}

/// Bounds concern the exact count model represented by the supplied float words.
/// Statistical, abstraction and online computation-cost errors are additional.
#[derive(Clone, Debug, PartialEq)]
pub struct StationaryPolicyIntervalEstimateV1 {
    pub model_digest: Digest32,
    pub baseline_action_indices: Vec<usize>,
    pub proposed_action_indices: Vec<usize>,
    pub baseline_value_intervals_f64: Vec<[f64; 2]>,
    pub advantage_intervals_f64: Vec<Vec<[f64; 2]>>,
    pub selected_gain_lower_f64: Vec<f64>,
    pub contraction_upper_f64: f64,
    pub width_upper_history_f64: Vec<f64>,
    pub backup_width_upper_history_f64: Vec<f64>,
    pub status: StationaryPolicyIntervalStatusV1,
    pub completed_operations: u64,
    pub authority: AuthorityPosture,
}

fn width(interval: [f64; 2]) -> f64 {
    if interval[0] == interval[1] {
        0.0
    } else {
        (interval[1] - interval[0]).next_up()
    }
}

fn backup(
    model: &FrozenMomentNduModelV1,
    state: usize,
    action: usize,
    values: &[f64],
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<[f64; 2], StationaryNduError> {
    let selected = &model.states[state][action];
    let atoms: Vec<_> = selected
        .transitions
        .iter()
        .map(|atom| MomentContinuationAtomV1 {
            count: atom.count,
            value: values[atom.next_state],
        })
        .collect();
    let point = moment_ndu::evaluate(&model.profile, &atoms, selected.reward, control, completed)
        .map_err(StationaryNduError::Backup)?;
    Ok(moment_ndu_enclosure::enclose(
        &model.profile,
        &atoms,
        selected.reward,
        point.value_f64,
        control,
        completed,
    )
    .map_err(StationaryNduError::Backup)?
    .root_interval_f64)
}

/// Start from the whole admitted domain; no oracle or unverified initial bracket.
/// All endpoint and candidate backups share one cumulative work counter.
pub fn improve_stationary_policy_interval_controlled_v1(
    model: &FrozenMomentNduModelV1,
    baseline: &[usize],
    options: StationaryPolicyIntervalOptionsV1,
    control: &WorkControlV1,
) -> Result<StationaryPolicyIntervalEstimateV1, StationaryNduError> {
    let mut completed = 0;
    moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
    let validated = MomentNduProfileV1::new_monotone_range_v2(model.profile.parameters)
        .map_err(StationaryNduError::Backup)?;
    let bound = model.profile.parameters.bound;
    if bound > 4.0
        || options.maximum_sweeps == 0
        || options.maximum_sweeps > 4_096
        || !options.target_width.is_finite()
        || options.target_width < 0.0
        || !options.minimum_advantage.is_finite()
        || options.minimum_advantage < 0.0
        || options.minimum_advantage > bound
        || baseline.len() != model.states.len()
        || baseline
            .iter()
            .zip(&model.states)
            .any(|(action, actions)| *action >= actions.len())
    {
        return Err(StationaryNduError::InvalidOptions);
    }
    let mut lower = vec![-bound; baseline.len()];
    let mut upper = vec![0.0; baseline.len()];
    let mut history = vec![bound];
    let mut backup_history = Vec::new();
    let mut status = StationaryPolicyIntervalStatusV1::SweepLimitReached;
    for _ in 0..options.maximum_sweeps {
        let mut next_lower = Vec::with_capacity(baseline.len());
        let mut next_upper = Vec::with_capacity(baseline.len());
        let mut eta = 0.0_f64;
        for (state, action) in baseline.iter().enumerate() {
            let lo = backup(model, state, *action, &lower, control, &mut completed)?;
            let hi = backup(model, state, *action, &upper, control, &mut completed)?;
            eta = eta.max((width(lo) + width(hi)).next_up());
            next_lower.push(lower[state].max(lo[0]));
            next_upper.push(upper[state].min(hi[1]));
            if next_lower[state] > next_upper[state] {
                return Err(StationaryNduError::InvalidOptions);
            }
        }
        let unchanged = next_lower == lower && next_upper == upper;
        lower = next_lower;
        upper = next_upper;
        let maximum_width = lower
            .iter()
            .zip(&upper)
            .map(|(lo, hi)| width([*lo, *hi]))
            .fold(0.0_f64, f64::max)
            .min(bound);
        history.push(maximum_width);
        backup_history.push(eta);
        moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
        if maximum_width <= options.target_width {
            status = StationaryPolicyIntervalStatusV1::TargetWidthReached;
            break;
        }
        if unchanged {
            status = StationaryPolicyIntervalStatusV1::EndpointStagnation;
            break;
        }
    }
    let mut proposed = baseline.to_vec();
    let mut gains = vec![0.0; baseline.len()];
    let mut advantages = Vec::with_capacity(baseline.len());
    for (state, actions) in model.states.iter().enumerate() {
        let mut rows = Vec::with_capacity(actions.len());
        let mut best = options.minimum_advantage;
        for action in 0..actions.len() {
            if action == baseline[state] {
                rows.push([0.0, 0.0]);
                continue;
            }
            let lo = backup(model, state, action, &lower, control, &mut completed)?;
            let hi = backup(model, state, action, &upper, control, &mut completed)?;
            let interval = [
                (lo[0] - upper[state]).next_down(),
                (hi[1] - lower[state]).next_up(),
            ];
            if interval[0] > interval[1] || interval.iter().any(|value| !value.is_finite()) {
                return Err(StationaryNduError::InvalidOptions);
            }
            if interval[0] > best {
                best = interval[0];
                proposed[state] = action;
                gains[state] = interval[0];
            }
            rows.push(interval);
        }
        advantages.push(rows);
        moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
    }
    moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
    Ok(StationaryPolicyIntervalEstimateV1 {
        model_digest: model.digest,
        baseline_action_indices: baseline.to_vec(),
        proposed_action_indices: proposed,
        baseline_value_intervals_f64: lower
            .into_iter()
            .zip(upper)
            .map(|(lo, hi)| [lo, hi])
            .collect(),
        advantage_intervals_f64: advantages,
        selected_gain_lower_f64: gains,
        contraction_upper_f64: validated.contraction_f64(),
        width_upper_history_f64: history,
        backup_width_upper_history_f64: backup_history,
        status,
        completed_operations: completed,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "stationary_ndu_policy_interval_tests.rs"]
mod tests;
