use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use crate::MomentNduProfileV1;
use crate::ResearchMomentTaskV1;
use crate::ResearchOccupancyBindingsV1;
use crate::ResearchOccupancyModelV1;
use crate::ResearchOccupancyPolicyV1;
use crate::ResearchOccupancyRadiusV1;
use crate::ResearchOccupancyScopeV1;
use crate::bind_research_occupancy_scope_controlled_v1;
use super::Budget;
use super::E;
use super::ResearchHistoryCalibrationV1;
use super::ResearchHistoryExtraErrorV1;
use super::numeric;

pub(super) struct Validated {
    pub task_identity: Digest32,
    pub input_identity: Digest32,
    pub profile: MomentNduProfileV1,
    pub models: Vec<ResearchOccupancyModelV1>,
    pub canonical_scopes: Vec<ResearchOccupancyScopeV1>,
    pub initial_term: u64,
    pub twice_lipschitz_upper: f64,
    pub extra_upper: f64,
}

///378 bounds this exact inherited binder, including its complete task validation.
pub(super) fn bind(
    task: &ResearchMomentTaskV1,
    policy: &ResearchOccupancyPolicyV1,
    model: &ResearchOccupancyModelV1,
    bindings: ResearchOccupancyBindingsV1,
    budget: &mut Budget<'_>,
) -> Result<ResearchOccupancyScopeV1, E> {
    budget.reserve(/*units*/ 378)?;
    budget.work.scope_reserved_operations += 378;
    budget.work.scope_calls_started += 1;
    let result = bind_research_occupancy_scope_controlled_v1(
        task, policy, model, bindings, budget.control,
    ).map_err(E::Occupancy)?;
    budget.work.scope_calls_completed += 1;
    Ok(result)
}

fn radius(
    radius: ResearchOccupancyRadiusV1,
    active: bool,
    unit: u64,
    hash: &mut Digest32Builder,
) -> Result<u64, E> {
    if !active && radius != ResearchOccupancyRadiusV1::Known(0) {
        return Err(E::InvalidInput("history radius padding"));
    }
    let (tag, value) = match radius {
        ResearchOccupancyRadiusV1::Known(value) => (0, value),
        ResearchOccupancyRadiusV1::Unknown => (1, unit),
    };
    if value > unit {
        return Err(E::InvalidInput("history radius bound"));
    }
    hash.update(&[tag]);
    hash.update(&value.to_be_bytes());
    Ok(value)
}

pub(super) fn validate(
    task: &ResearchMomentTaskV1,
    calibration: &ResearchHistoryCalibrationV1,
    budget: &mut Budget<'_>,
) -> Result<Validated, E> {
    budget.step()?;
    let layout = crate::research_moment_graph::validated_research_moment_identity_v1(
        task, budget.control, &mut budget.work.budgeted_operations,
    ).map_err(E::Moment)?;
    let n = usize::from(calibration.latent_states);
    let q = calibration.probability_bits;
    let s = calibration.radius_bits;
    if !(1..=4).contains(&n) || !(1..=20).contains(&q) || s > 20
        || calibration.actions.len() != task.actions.len()
    {
        return Err(E::InvalidInput("history calibration dimensions"));
    }
    let profile = MomentNduProfileV1::new_monotone_range_v2(task.parameters)
        .map_err(E::Backup)?;
    let p = task.parameters;
    let extra_upper = match calibration.extra_error {
        ResearchHistoryExtraErrorV1::DeclaredUpper(value)
            if value.is_finite() && value >= 0.0 => value.min(p.bound),
        ResearchHistoryExtraErrorV1::DeclaredUpper(_) =>
            return Err(E::InvalidInput("history extra error")),
        ResearchHistoryExtraErrorV1::Unknown => p.bound,
    };
    let mut hash = Digest32Builder::default();
    hash.update(b"hepta.calibrated-history.d2.common-input.v1\0");
    hash.update(layout.as_array());
    hash.update(&[calibration.latent_states, q, s]);
    match calibration.extra_error {
        ResearchHistoryExtraErrorV1::DeclaredUpper(value) => {
            hash.update(&[0]);
            hash.update(&value.to_bits().to_be_bytes());
        }
        ResearchHistoryExtraErrorV1::Unknown => hash.update(&[1]),
    }
    let unit = 1_u64 << s;
    let d = radius(calibration.initial_radius, /*active*/ true, unit, &mut hash)?;
    let initial_term = d.checked_mul(1_u64 << (2 * q)).ok_or(E::Arithmetic)?;
    let mut models = Vec::with_capacity(task.actions.len());
    let mut canonical_scopes = Vec::with_capacity(task.actions.len());
    for (first, (action, model)) in task.actions.iter().zip(&calibration.actions).enumerate() {
        budget.step()?;
        numeric::validate_loss(action.loss_rate_ticks, p.reward_bound)?;
        for observation in &action.observations {
            for second in &observation.actions {
                budget.step()?;
                numeric::validate_loss(second.loss_rate_ticks, p.reward_bound)?;
                for terminal in &second.outcomes {
                    budget.step()?;
                    numeric::validate_loss(terminal.terminal_loss_ticks, p.bound)?;
                }
            }
        }
        for (i, value) in model.first_radii.iter().copied().enumerate() {
            budget.step()?;
            radius(value, i < n, unit, &mut hash)?;
        }
        for y in 0..4 {
            for second in 0..4 {
                for j in 0..4 {
                    budget.step()?;
                    let active = j < n && action.observations.get(y)
                        .is_some_and(|history| second < history.actions.len());
                    radius(model.second_radii[y][second][j], active, unit, &mut hash)?;
                }
            }
        }
        let model = ResearchOccupancyModelV1::new(
            [calibration.latent_states, action.observations.len() as u8],
            [q, s], calibration.initial, model.joint,
        );
        let policy = ResearchOccupancyPolicyV1::new(first as u8, [[0; 4]; 4]);
        let scope = bind(task, &policy, &model, calibration.bindings, budget)?;
        // These include exact parameters, full task, initial law, joint arrays and bindings.
        hash.update(scope.identity().as_array());
        models.push(model);
        canonical_scopes.push(scope);
    }
    let task_identity = canonical_scopes[0].task_identity();
    if canonical_scopes.iter().any(|scope| scope.task_identity() != task_identity) {
        return Err(E::InvalidInput("history common task identity"));
    }
    budget.step()?;
    Ok(Validated {
        task_identity, input_identity: hash.finish(),
        twice_lipschitz_upper: numeric::twice_lipschitz_upper(&profile)?,
        profile, models, canonical_scopes, initial_term, extra_upper,
    })
}
