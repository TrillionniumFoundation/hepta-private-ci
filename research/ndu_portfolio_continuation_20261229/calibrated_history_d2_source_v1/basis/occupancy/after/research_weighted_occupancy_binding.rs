use codex_hepta_types::Digest32Builder;
use crate::ResearchMomentTaskV1;
use crate::WorkControlV1;
use super::E;
use super::ResearchOccupancyBindingsV1;
use super::ResearchOccupancyModelV1;
use super::ResearchOccupancyPolicyV1;
use super::ResearchOccupancyScopeV1;
use super::charge;
use super::core;

/// All policies are completed on visible histories, including unreachable ones.
pub(super) fn bind(
    task: &ResearchMomentTaskV1,
    policy: &ResearchOccupancyPolicyV1,
    model: &ResearchOccupancyModelV1,
    bindings: ResearchOccupancyBindingsV1,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<ResearchOccupancyScopeV1, E> {
    charge(control, completed)?;
    let layout = crate::research_moment_graph::validated_research_moment_identity_v1(
        task, control, completed,
    ).map_err(E::Moment)?;
    let model_identity = core::model(model, control, completed)?;
    if usize::from(policy.first) >= task.actions.len() {
        return Err(E::InvalidInput("occupancy first action"));
    }
    let mut policy_hash = Digest32Builder::default();
    policy_hash.update(b"hepta.occupancy.visible-policy.v1\0");
    policy_hash.update(layout.as_array());
    policy_hash.update(&[policy.first]);
    for action in 0..4 {
        for observation in 0..4 {
            charge(control, completed)?;
            let choice = policy.second[action][observation];
            match task.actions.get(action).and_then(|a| a.observations.get(observation)) {
                Some(history) if usize::from(choice) < history.actions.len() => {}
                None if choice == 0 => {}
                Some(_) | None => return Err(E::InvalidInput("occupancy visible policy")),
            }
        }
        policy_hash.update(&policy.second[action]);
    }
    let selected = &task.actions[usize::from(policy.first)];
    let [n, y] = model.dimensions.map(usize::from);
    if y != selected.observations.len() {
        return Err(E::InvalidInput("occupancy visible dimension"));
    }
    let total: u64 = selected.observations.iter().map(|o| u64::from(o.count)).sum();
    let square_bits = u32::from(model.bits[0]) * 2;
    for observation in 0..y {
        charge(control, completed)?;
        let mut weight = 0_u64;
        for i in 0..n {
            for j in 0..n {
                charge(control, completed)?;
                let mass = model.initial[i].checked_mul(model.joint[i][j][observation])
                    .ok_or(E::Arithmetic)?;
                weight = weight.checked_add(mass).ok_or(E::Arithmetic)?;
            }
        }
        // Reduce the dyadic fraction before comparing with the moment count law.
        // A direct cross product can require 70 bits; this product is <= total.
        let shift = weight.trailing_zeros().min(square_bits);
        let numerator = weight >> shift;
        let denominator = (1_u64 << square_bits) >> shift;
        if total % denominator != 0 {
            return Err(E::VisibleLawMismatch);
        }
        let expected = numerator.checked_mul(total / denominator).ok_or(E::Arithmetic)?;
        if expected != u64::from(selected.observations[observation].count) {
            return Err(E::VisibleLawMismatch);
        }
    }
    let mut task_hash = Digest32Builder::default();
    task_hash.update(b"hepta.occupancy.moment-task.v1\0");
    task_hash.update(layout.as_array());
    let p = task.parameters;
    for value in [p.delta, p.rho, p.lambda, p.beta, p.bound, p.reward_bound] {
        task_hash.update(&value.to_bits().to_be_bytes());
    }
    let task_identity = task_hash.finish();
    let policy_identity = policy_hash.finish();
    let mut hash = Digest32Builder::default();
    hash.update(b"hepta.occupancy.scope.v1\0");
    for digest in [task_identity, policy_identity, model_identity] {
        hash.update(digest.as_array());
    }
    for digest in [
        bindings.cell[0], bindings.cell[1], bindings.encoder,
        bindings.models[0], bindings.models[1], bindings.joint_outcomes,
        bindings.calibration.0, bindings.clocks[0], bindings.clocks[1],
    ] {
        charge(control, completed)?;
        if digest.is_zero() {
            return Err(E::InvalidInput("occupancy empty semantic binding"));
        }
        hash.update(digest.as_array());
    }
    for counter in [bindings.calibration.1, bindings.at[0], bindings.at[1]] {
        hash.update(&counter.to_be_bytes());
    }
    let digest = hash.finish();
    charge(control, completed)?;
    Ok(ResearchOccupancyScopeV1 {
        task: task_identity,
        policy: policy_identity,
        model: model_identity,
        bindings,
        digest,
    })
}
