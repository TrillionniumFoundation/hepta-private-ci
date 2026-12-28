//! Finite empirical planning over a frozen hidden-reward observation model.
//! Feasibility depends only on visible stage and remaining deterministic budget.
//! The result is advisory: no owner, decoder, learned model or policy is mutated.

use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::FrozenRiskObservationModelV1;
use super::RiskFilterError;
use super::RiskInformationStateV1;
use super::add_log_mass;
use super::finite;
use super::log_sum_exp;
use crate::WorkControlError;
use crate::WorkControlV1;

/// One to four mandatory stages, followed by the reserved terminal operation.
/// Rewards already include any utility cost; action costs only constrain budget.
#[derive(Clone, Debug, PartialEq)]
pub struct RiskFiniteHorizonRequestV1 {
    pub actions_by_stage: Vec<Vec<usize>>,
    pub action_costs: Vec<u64>,
    pub budget: u64,
    pub terminal_reserve: u64,
    pub terminal_rewards: Vec<f64>,
    /// Global expanded nodes, including leaves, across all candidate actions.
    /// Must be between 1 and 65,536; exhaustion returns no partial decision.
    pub max_nodes: u64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct RiskFiniteHorizonDecisionV1 {
    pub model_digest: Digest32,
    pub selected_action: usize,
    /// log W(q): the optimized future exponential moment under normalized q.
    pub future_log_moment: f64,
    /// log E[exp(-eta * total reward) 1{the supplied observed history}].
    pub history_joint_log_moment: f64,
    /// log E[exp(-eta * total reward) | the supplied observed history].
    /// These are log moments, not certainty equivalents or physical probabilities.
    pub conditional_total_log_moment: f64,
    pub expanded_nodes: u64,
    pub evaluated_actions: u64,
}

impl RiskFiniteHorizonDecisionV1 {
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RiskFiniteHorizonError {
    InvalidRequest(&'static str),
    BudgetInfeasible,
    Arithmetic,
    NodeLimitExceeded { limit: u64 },
    Filter(RiskFilterError),
    WorkControl(WorkControlError),
}

impl fmt::Display for RiskFiniteHorizonError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for RiskFiniteHorizonError {}

impl From<RiskFilterError> for RiskFiniteHorizonError {
    fn from(error: RiskFilterError) -> Self {
        Self::Filter(error)
    }
}

impl From<WorkControlError> for RiskFiniteHorizonError {
    fn from(error: WorkControlError) -> Self {
        Self::WorkControl(error)
    }
}

/// Exhaust all reachable observation branches and affordable legal actions.
/// Minimizing the positive exponential moment maximizes fixed-eta entropic NDU.
/// Ties retain the first declared action. This is an f64 point calculation for
/// the empirical kernel, with no numerical or population error certificate.
/// WorkControl operation counts are expanded nodes, not measured compute cost.
pub fn plan_finite_risk_v1(
    model: &FrozenRiskObservationModelV1,
    state: &RiskInformationStateV1,
    request: &RiskFiniteHorizonRequestV1,
    control: &WorkControlV1,
) -> Result<RiskFiniteHorizonDecisionV1, RiskFiniteHorizonError> {
    control.checkpoint(0)?;
    if state.model_digest != model.digest {
        return Err(RiskFilterError::ModelMismatch.into());
    }
    let horizon = request.actions_by_stage.len();
    if !(1..=4).contains(&horizon)
        || request.action_costs.len() != model.shape.actions
        || request.terminal_rewards.len() != model.shape.states
        || request
            .terminal_rewards
            .iter()
            .any(|value| !value.is_finite())
        || !(1..=65_536).contains(&request.max_nodes)
    {
        return Err(RiskFiniteHorizonError::InvalidRequest(
            "shape or numeric domain",
        ));
    }
    let mut suffix_cost = vec![request.terminal_reserve; horizon + 1];
    for stage in (0..horizon).rev() {
        let actions = &request.actions_by_stage[stage];
        if actions.is_empty() || actions.len() > model.shape.actions {
            return Err(RiskFiniteHorizonError::InvalidRequest("legal action set"));
        }
        let mut seen = vec![false; model.shape.actions];
        let mut minimum = u64::MAX;
        for action in actions {
            if *action >= model.shape.actions || seen[*action] {
                return Err(RiskFiniteHorizonError::InvalidRequest("legal action set"));
            }
            seen[*action] = true;
            minimum = minimum.min(request.action_costs[*action]);
        }
        suffix_cost[stage] = suffix_cost[stage + 1]
            .checked_add(minimum)
            .ok_or(RiskFiniteHorizonError::Arithmetic)?;
    }
    if request.budget < suffix_cost[0] {
        return Err(RiskFiniteHorizonError::BudgetInfeasible);
    }
    let mut planner = Planner {
        model,
        request,
        control,
        suffix_cost,
        expanded_nodes: 0,
        evaluated_actions: 0,
    };
    let (future_log_moment, selected_action) =
        planner.solve(state, /*stage*/ 0, request.budget)?;
    let history_joint_log_moment = add_log_mass(state.log_risk_mass, future_log_moment)?;
    let conditional_total_log_moment =
        add_log_mass(history_joint_log_moment, -state.log_history_probability)?;
    control.checkpoint(planner.expanded_nodes)?;
    Ok(RiskFiniteHorizonDecisionV1 {
        model_digest: model.digest,
        selected_action: selected_action
            .ok_or(RiskFiniteHorizonError::InvalidRequest("empty horizon"))?,
        future_log_moment,
        history_joint_log_moment,
        conditional_total_log_moment,
        expanded_nodes: planner.expanded_nodes,
        evaluated_actions: planner.evaluated_actions,
    })
}

struct Planner<'a> {
    model: &'a FrozenRiskObservationModelV1,
    request: &'a RiskFiniteHorizonRequestV1,
    control: &'a WorkControlV1,
    suffix_cost: Vec<u64>,
    expanded_nodes: u64,
    evaluated_actions: u64,
}

impl Planner<'_> {
    fn solve(
        &mut self,
        state: &RiskInformationStateV1,
        stage: usize,
        remaining: u64,
    ) -> Result<(f64, Option<usize>), RiskFiniteHorizonError> {
        if self.expanded_nodes >= self.request.max_nodes {
            return Err(RiskFiniteHorizonError::NodeLimitExceeded {
                limit: self.request.max_nodes,
            });
        }
        self.expanded_nodes += 1;
        self.control.checkpoint(self.expanded_nodes)?;
        if stage == self.request.actions_by_stage.len() {
            let center = state
                .risk
                .iter()
                .zip(&self.request.terminal_rewards)
                .filter(|(mass, _)| **mass > 0.0)
                .map(|(_, reward)| *reward)
                .fold(f64::INFINITY, f64::min);
            let scale = finite(self.model.eta * center, "terminal absolute risk exponent")?;
            if center != 0.0 && scale == 0.0 {
                return Err(
                    RiskFilterError::NumericalFailure("terminal risk exponent underflow").into(),
                );
            }
            // q is normalized by contract. A constant terminal reward has this
            // exact identity; recomputing logsumexp(log q) would introduce a
            // spurious nonzero continuation from normalization roundoff.
            if state
                .risk
                .iter()
                .zip(&self.request.terminal_rewards)
                .all(|(mass, reward)| *mass == 0.0 || *reward == center)
            {
                return Ok((-scale, None));
            }
            let mut terms = Vec::new();
            for (mass, reward) in state.risk.iter().zip(&self.request.terminal_rewards) {
                if *mass > 0.0 {
                    let delta = finite(*reward - center, "terminal reward difference")?;
                    let exponent = finite(self.model.eta * delta, "terminal risk exponent")?;
                    if delta != 0.0 && exponent == 0.0 {
                        return Err(RiskFilterError::NumericalFailure(
                            "terminal risk exponent underflow",
                        )
                        .into());
                    }
                    terms.push(finite(mass.ln() - exponent, "terminal log weight")?);
                }
            }
            return Ok((add_log_mass(-scale, log_sum_exp(&terms)?)?, None));
        }
        // This temporary state is a computational origin. Reset only its log
        // scales to obtain each one-step tilted mass without subtracting large
        // cumulative logs; both physical/risk posteriors remain unchanged.
        let mut local = state.clone();
        local.log_history_probability = 0.0;
        local.log_risk_mass = 0.0;
        let mut best: Option<(f64, usize)> = None;
        let request = self.request;
        for action in &request.actions_by_stage[stage] {
            let Some(next_budget) = remaining.checked_sub(request.action_costs[*action]) else {
                continue;
            };
            if next_budget < self.suffix_cost[stage + 1] {
                continue;
            }
            self.evaluated_actions += 1;
            let mut branches = Vec::new();
            for observation in 0..self.model.shape.observations {
                self.control.checkpoint(self.expanded_nodes)?;
                let child = match self.model.observe(&local, *action, observation) {
                    Ok(child) => child,
                    Err(RiskFilterError::ImpossibleObservation) => continue,
                    Err(error) => return Err(error.into()),
                };
                let (future, _) = self.solve(&child, stage + 1, next_budget)?;
                // The risk branch mass already includes the observation event.
                branches.push(add_log_mass(child.log_risk_mass, future)?);
            }
            let value = log_sum_exp(&branches)?;
            finite(value, "action log moment")?;
            if best.as_ref().is_none_or(|(current, _)| value < *current) {
                best = Some((value, *action));
            }
        }
        best.map(|(value, action)| (value, Some(action)))
            .ok_or(RiskFiniteHorizonError::BudgetInfeasible)
    }
}

#[cfg(test)]
#[path = "risk_finite_horizon_tests.rs"]
mod tests;
