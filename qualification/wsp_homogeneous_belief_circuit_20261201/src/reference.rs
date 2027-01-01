//! Independent finite policy-tree enumeration for the public controls only.
//! It uses normalized Bayes updates and explicit branch weights, never compiled
//! matrices, nodes, branch builders, terminal pullbacks, or ReLU evaluation.
//! The Rat primitive and the declared input constants are shared deliberately.
use crate::Error;
use crate::Evaluation;
use crate::Model;
use crate::Rat;
use crate::Result;
use crate::State;
use crate::Work;
use std::cmp::Ordering;

#[derive(Clone, Debug)]
struct RefState {
    tick: usize,
    budget: usize,
    broken: bool,
    pending: Option<(usize, usize)>,
    charge: Rat,
    elapsed: Rat,
    history: Vec<(usize, usize, usize)>,
}
impl From<&State> for RefState {
    fn from(s: &State) -> Self {
        Self {
            tick: s.tick,
            budget: s.budget,
            broken: s.broken,
            pending: s.pending.as_ref().map(|p| (p.source_tick, p.due_tick)),
            charge: s.charges,
            elapsed: s.elapsed,
            history: s
                .history
                .iter()
                .map(|o| (o.source_tick, o.due_tick, o.symbol))
                .collect(),
        }
    }
}
#[derive(Clone, Debug)]
pub enum Plan {
    Terminal(usize),
    Continue { action: usize, children: Vec<Plan> },
}
impl Plan {
    fn action(&self) -> usize {
        match self {
            Self::Terminal(a) | Self::Continue { action: a, .. } => *a,
        }
    }
}

fn allowed(model: &Model, s: &RefState) -> Vec<usize> {
    let mut actions = vec![0];
    if s.tick < model.transition.len() {
        actions.push(1);
        if s.budget > 0
            && !s.broken
            && s.pending.is_none()
            && s.tick + model.delay[s.tick] <= model.transition.len()
        {
            actions.push(2);
        }
        if s.broken {
            actions.push(3);
        }
    }
    actions.extend([4, 5]);
    actions
}
fn is_due(model: &Model, s: &RefState, action: usize) -> bool {
    let request = if action == 2 {
        Some((s.tick, s.tick + model.delay[s.tick]))
    } else {
        s.pending
    };
    request.is_some_and(|(_, due)| due == s.tick + 1)
}
// Completion ordinal: 0 is no observation/failure, 1/2 are successful symbols0/1.
fn next_state(
    model: &Model,
    s: &RefState,
    action: usize,
    completion: usize,
    work: &mut Work,
) -> Result<RefState> {
    work.charge("reference_controller_step_attempts")?;
    if !allowed(model, s).contains(&action) || action == 0 || action >= 4 {
        return Err(Error::Invalid("reference legal continuation"));
    }
    let mut out = s.clone();
    if action == 2 {
        out.budget -= 1;
        out.pending = Some((s.tick, s.tick + model.delay[s.tick]));
        out.charge = out.charge.add(model.read_fee[s.tick], work)?;
    }
    if action == 3 {
        out.broken = false;
        out.charge = out.charge.add(model.repair_price, work)?;
    }
    out.elapsed = out.elapsed.add(model.duration[s.tick], work)?;
    out.charge = out
        .charge
        .add(model.latency_price.mul(model.duration[s.tick], work)?, work)?;
    out.tick += 1;
    if is_due(model, s, action) {
        let (source, due) = out
            .pending
            .take()
            .ok_or(Error::Invalid("reference pending"))?;
        if completion == 0 {
            out.broken = true;
        } else {
            out.history.push((source, due, completion - 1));
        }
    } else if completion != 0 {
        return Err(Error::Invalid("reference premature observation"));
    }
    Ok(out)
}
fn enumerate_at(model: &Model, state: &RefState, work: &mut Work) -> Result<Vec<Plan>> {
    let mut answer = Vec::new();
    for action in allowed(model, state) {
        if action == 0 || action >= 4 {
            work.charge("reference_plan_constructions")?;
            answer.push(Plan::Terminal(action));
            continue;
        }
        let count = if is_due(model, state, action) { 3 } else { 1 };
        let mut products: Vec<Vec<Plan>> = vec![Vec::new()];
        for completion in 0..count {
            let after = next_state(model, state, action, completion, work)?;
            let children = enumerate_at(model, &after, work)?;
            let mut expanded = Vec::new();
            for prefix in &products {
                for child in &children {
                    work.charge("reference_policy_product_attempts")?;
                    if expanded.len() >= 512 {
                        return Err(Error::Invalid("reference policy cap"));
                    }
                    let mut row = prefix.clone();
                    row.push(child.clone());
                    expanded.push(row);
                }
            }
            products = expanded;
        }
        for children in products {
            work.charge("reference_plan_constructions")?;
            answer.push(Plan::Continue { action, children });
        }
    }
    if answer.len() > 512 {
        return Err(Error::Invalid("reference root policy cap"));
    }
    Ok(answer)
}
fn push_mass(model: &Model, tick: usize, beta: [Rat; 2], work: &mut Work) -> Result<[Rat; 2]> {
    let a = beta[0]
        .mul(model.transition[tick][0][0], work)?
        .add(beta[1].mul(model.transition[tick][1][0], work)?, work)?;
    let b = beta[0]
        .mul(model.transition[tick][0][1], work)?
        .add(beta[1].mul(model.transition[tick][1][1], work)?, work)?;
    Ok([a, b])
}
fn policy_value(
    model: &Model,
    state: &RefState,
    beta: [Rat; 2],
    plan: &Plan,
    work: &mut Work,
) -> Result<Rat> {
    work.charge("reference_policy_node_evaluations")?;
    match plan {
        Plan::Terminal(action) => {
            if *action == 0 {
                return Ok(Rat::ZERO);
            }
            let mut future = beta;
            for t in state.tick..model.transition.len() {
                future = push_mass(model, t, future, work)?;
            }
            let two = Rat::new(2, 1)?;
            let positive = two.mul(future[1], work)?.sub(Rat::ONE, work)?;
            if *action == 5 {
                Ok(positive)
            } else {
                positive.neg(work)
            }
        }
        Plan::Continue { action, children } => {
            let predicted = push_mass(model, state.tick, beta, work)?;
            let due = is_due(model, state, *action);
            let count = if due { 3 } else { 1 };
            if children.len() != count {
                return Err(Error::Invalid("reference policy arity"));
            }
            let mut value = Rat::ZERO;
            for (completion, child) in children.iter().enumerate() {
                let (probability, posterior) = if !due {
                    (Rat::ONE, predicted)
                } else if completion == 0 {
                    (model.failure, predicted)
                } else {
                    let symbol = completion - 1;
                    let weighted = [
                        predicted[0].mul(model.emission[state.tick][0][symbol], work)?,
                        predicted[1].mul(model.emission[state.tick][1][symbol], work)?,
                    ];
                    let likelihood = weighted[0].add(weighted[1], work)?;
                    let probability = Rat::ONE.sub(model.failure, work)?.mul(likelihood, work)?;
                    if probability.zero() {
                        work.charge("reference_zero_weight_branches_skipped")?;
                        continue; // Never divide by zero or evaluate the child.
                    }
                    (
                        probability,
                        [
                            weighted[0].div(likelihood, work)?,
                            weighted[1].div(likelihood, work)?,
                        ],
                    )
                };
                if probability.zero() {
                    work.charge("reference_zero_weight_branches_skipped")?;
                    continue;
                }
                let after = next_state(model, state, *action, completion, work)?;
                let fee = after.charge.sub(state.charge, work)?;
                let future = policy_value(model, &after, posterior, child, work)?;
                value = value.add(probability.mul(future.sub(fee, work)?, work)?, work)?;
            }
            Ok(value)
        }
    }
}

#[derive(Debug)]
pub struct Oracle {
    pub plans: Vec<Plan>,
    model: Model,
    state: RefState,
}
#[derive(Debug)]
pub struct ReferenceEvaluation {
    pub output: Evaluation,
    pub every_policy_value: Vec<Rat>,
}
impl Oracle {
    pub fn enumerate(model: &Model, state: &State, work: &mut Work) -> Result<Self> {
        let state = RefState::from(state);
        let plans = enumerate_at(model, &state, work)?;
        Ok(Self {
            plans,
            model: model.clone(),
            state,
        })
    }
    pub fn evaluate_all(&self, z: [Rat; 3], work: &mut Work) -> Result<ReferenceEvaluation> {
        if !z[2].positive() || !z[0].nonnegative() || !z[1].nonnegative() {
            return Err(Error::Invalid("reference positive-b cone"));
        }
        let beta = [z[0].div(z[2], work)?, z[1].div(z[2], work)?];
        let mut q: [Option<Rat>; 6] = [None; 6];
        let mut every = Vec::new();
        for plan in &self.plans {
            work.charge("reference_complete_policy_evaluations")?;
            let value = z[2].mul(
                policy_value(&self.model, &self.state, beta, plan, work)?,
                work,
            )?;
            every.push(value);
            let action = plan.action();
            if q[action].is_none() || value.cmp(q[action].unwrap(), work)? == Ordering::Greater {
                q[action] = Some(value);
            }
        }
        let mut action = 0;
        let mut value = q[0].ok_or(Error::Invalid("reference STOP missing"))?;
        for (index, candidate) in q.iter().enumerate().skip(1) {
            if let Some(candidate) = candidate {
                if candidate.cmp(value, work)? == Ordering::Greater {
                    action = index;
                    value = *candidate;
                }
            }
        }
        Ok(ReferenceEvaluation {
            output: Evaluation { q, value, action },
            every_policy_value: every,
        })
    }
}
