//! Exact point-to-DAG binding; finite nonnegative policy-loss recurrence.
use crate::Error;
use crate::Result;
use crate::Work;
use crate::circuit::CertifiedPoint;
use crate::dyadic::Dyadic;
use std::cmp::Ordering;
pub const MAX_STATES: usize = 32;
pub const MAX_ACTIONS: usize = 6;
pub const MAX_EDGES: usize = 128;
#[derive(Clone, Debug)]
pub struct Edge {
    pub next: usize,
    pub weight: Dyadic,
}
#[derive(Clone, Debug)]
pub struct Action {
    pub id: u8,
    pub reward: Dyadic,
    pub edges: Vec<Edge>,
}
#[derive(Clone, Debug)]
pub struct State {
    pub actions: Vec<Action>,
}
#[derive(Clone, Debug)]
pub struct Dag {
    pub states: Vec<State>,
}
/// Common exact positive b per state; no actual floating division.
#[derive(Clone, Debug)]
pub struct Binding {
    pub scale: Dyadic,
    pub output_nodes: Vec<usize>,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ActionStatus {
    SingleLegal,
    StrictCertified,
    NotCertified,
}
#[derive(Clone, Debug)]
pub struct Decision {
    pub state: usize,
    pub action_id: u8,
    pub status: ActionStatus,
    pub raw_selected_bits: u64,
    pub local_homogeneous_regret_upper: Dyadic,
    pub local_regret_upper: Dyadic,
    pub exact_local_regret: Dyadic,
    pub normalized_output_error_upper: Vec<Dyadic>,
}
#[derive(Clone, Debug)]
pub struct ReferenceAction {
    pub state: usize,
    pub action_id: u8,
    pub exact_q: Dyadic,
}
#[derive(Clone, Debug, Default)]
pub struct Prefix {
    pub reference_actions: Vec<ReferenceAction>,
    pub reference_values: Vec<(usize, Dyadic)>,
    pub bound_outputs: Vec<(usize, u8, usize)>,
    pub decisions: Vec<Decision>,
    pub loss_bounds: Vec<(usize, Dyadic)>,
    pub complete: bool,
}
#[derive(Clone, Debug)]
pub struct Certificate {
    decisions: Vec<Decision>,
    loss_upper: Vec<Dyadic>,
    exact_optimal_values: Vec<Dyadic>,
}
impl Certificate {
    pub fn decisions(&self) -> &[Decision] {
        &self.decisions
    }
    pub fn loss_upper(&self) -> &[Dyadic] {
        &self.loss_upper
    }
    pub fn exact_optimal_values(&self) -> &[Dyadic] {
        &self.exact_optimal_values
    }
    pub fn has_external_model_authority(&self) -> bool {
        false
    }
}
impl Dag {
    fn validate(&self) -> Result<()> {
        if self.states.is_empty() || self.states.len() > MAX_STATES {
            return Err(Error::Invalid("DAG state count"));
        }
        let mut edge_count = 0usize;
        for (i, state) in self.states.iter().enumerate() {
            if state.actions.is_empty() || state.actions.len() > MAX_ACTIONS {
                return Err(Error::Invalid("legal action count"));
            }
            let mut prior_id = None;
            for action in &state.actions {
                if action.id >= 6 || prior_id.is_some_and(|old| old >= action.id) {
                    return Err(Error::Invalid("sorted distinct original action IDs"));
                }
                prior_id = Some(action.id);
                edge_count = edge_count
                    .checked_add(action.edges.len())
                    .ok_or(Error::Capacity)?;
                if edge_count > MAX_EDGES {
                    return Err(Error::Invalid("edge cap"));
                }
                for edge in &action.edges {
                    if edge.next <= i || edge.next >= self.states.len() || edge.weight.is_negative()
                    {
                        return Err(Error::Invalid("nonnegative forward DAG edge"));
                    }
                }
            }
        }
        Ok(())
    }
    fn exact_reference(
        &self,
        work: &mut Work,
        prefix: &mut Prefix,
    ) -> Result<(Vec<Vec<Dyadic>>, Vec<Dyadic>)> {
        let mut q = vec![Vec::new(); self.states.len()];
        let mut v = vec![Dyadic::zero(); self.states.len()];
        for i in (0..self.states.len()).rev() {
            for action in &self.states[i].actions {
                work.charge("public_exact_reference_action", 1)?;
                let mut value = action.reward.clone();
                for edge in &action.edges {
                    work.charge("public_exact_reference_edge", 1)?;
                    let next = edge.weight.mul(&v[edge.next], work)?;
                    value = value.add(&next, work)?;
                }
                prefix.reference_actions.push(ReferenceAction {
                    state: i,
                    action_id: action.id,
                    exact_q: value.clone(),
                });
                q[i].push(value);
            }
            let mut best = q[i][0].clone();
            for value in q[i].iter().skip(1) {
                best = best.maximum(value, work)?;
            }
            v[i] = best.clone();
            prefix.reference_values.push((i, best));
        }
        Ok((q, v))
    }
}
pub fn certify(
    dag: &Dag,
    point: &CertifiedPoint,
    bindings: &[Binding],
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<Certificate> {
    if !prefix.reference_actions.is_empty()
        || !prefix.reference_values.is_empty()
        || !prefix.bound_outputs.is_empty()
        || !prefix.decisions.is_empty()
        || !prefix.loss_bounds.is_empty()
        || prefix.complete
    {
        return Err(Error::Invalid("fresh DAG prefix required"));
    }
    dag.validate()?;
    if bindings.len() != dag.states.len() {
        return Err(Error::Invalid("binding count"));
    }
    for (state, binding) in dag.states.iter().zip(bindings) {
        if binding.scale.is_zero()
            || binding.scale.is_negative()
            || binding.output_nodes.len() != state.actions.len()
        {
            return Err(Error::Invalid(
                "positive common scale and full legal outputs",
            ));
        }
        for &node in &binding.output_nodes {
            point.value(node)?;
        }
    }
    let (qstar, vstar) = dag.exact_reference(work, prefix)?;
    // All legal outputs of all states bind before any policy/loss claim.
    for (i, (state, binding)) in dag.states.iter().zip(bindings).enumerate() {
        for (j, action) in state.actions.iter().enumerate() {
            let node = binding.output_nodes[j];
            let expected = binding.scale.mul(&qstar[i][j], work)?;
            if point.value(node)?.ideal().cmp(&expected, work)? != Ordering::Equal {
                return Err(Error::Invalid(
                    "output is not homogeneous Qstar of this DAG",
                ));
            }
            prefix.bound_outputs.push((i, action.id, node));
        }
    }
    let mut selected = vec![0usize; dag.states.len()];
    for (i, (state, binding)) in dag.states.iter().zip(bindings).enumerate() {
        work.charge("point_action_decision", 1)?;
        // Signed zeros compare equal; ascending original IDs choose the first tie.
        let mut winner = 0usize;
        let mut best = point.value(binding.output_nodes[0])?.word().exact()?;
        for (j, &node) in binding.output_nodes.iter().enumerate().skip(1) {
            let score = point.value(node)?.word().exact()?;
            if score.cmp(&best, work)? == Ordering::Greater {
                winner = j;
                best = score;
            }
        }
        let chosen = point.value(binding.output_nodes[winner])?;
        let mut strict = true;
        let mut d_f = Dyadic::zero();
        let mut normalized_error = Vec::with_capacity(state.actions.len());
        for (j, &node) in binding.output_nodes.iter().enumerate() {
            let rival = point.value(node)?;
            normalized_error.push(rival.error().upper_ratio(&binding.scale, work)?);
            if j == winner {
                continue;
            }
            let rival_score = rival.word().exact()?;
            let gap = best.sub(&rival_score, work)?;
            let pair_error = chosen.error().add(rival.error(), work)?;
            if gap.cmp(&pair_error, work)? != Ordering::Greater {
                strict = false;
            }
            let upper = rival_score.sub(&best, work)?.add(&pair_error, work)?;
            d_f = d_f.maximum(&upper, work)?;
        }
        let d = d_f.upper_ratio(&binding.scale, work)?;
        let delta = vstar[i].sub(&qstar[i][winner], work)?;
        if delta.is_negative() || delta.cmp(&d, work)? == Ordering::Greater {
            return Err(Error::RoundingPremise);
        }
        let status = if state.actions.len() == 1 {
            ActionStatus::SingleLegal
        } else if strict {
            ActionStatus::StrictCertified
        } else {
            ActionStatus::NotCertified
        };
        prefix.decisions.push(Decision {
            state: i,
            action_id: state.actions[winner].id,
            status,
            raw_selected_bits: chosen.word().bits(),
            local_homogeneous_regret_upper: d_f,
            local_regret_upper: d,
            exact_local_regret: delta,
            normalized_output_error_upper: normalized_error,
        });
        selected[i] = winner;
    }
    let mut loss_upper = vec![Dyadic::zero(); dag.states.len()];
    for i in (0..dag.states.len()).rev() {
        work.charge("nonnegative_DAG_loss_state", 1)?;
        let mut value = prefix.decisions[i].local_regret_upper.clone();
        for edge in &dag.states[i].actions[selected[i]].edges {
            work.charge("nonnegative_DAG_loss_edge", 1)?;
            let next = edge.weight.mul(&loss_upper[edge.next], work)?;
            value = value.add(&next, work)?;
        }
        loss_upper[i] = value.clone();
        prefix.loss_bounds.push((i, value));
    }
    work.charge("DAG_final_admission", 1)?;
    let certificate = Certificate {
        decisions: prefix.decisions.clone(),
        loss_upper,
        exact_optimal_values: vstar,
    };
    prefix.complete = true;
    Ok(certificate)
}
