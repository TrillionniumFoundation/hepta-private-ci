//! Directly authored three-observation policy under the unchanged long-run
//! classification objective. State includes its observation clock. Numerical
//! advice proves neither observation provenance nor authority to act.

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use crate::HcsnLatticeStoppingHeadV1;

const BELIEFS: [[u64; 2]; 8] = [
    [1, 2],
    [1, 4],
    [3, 4],
    [1, 10],
    [1, 2],
    [9, 10],
    [1, 4],
    [3, 4],
];
const ACTIONS: [u8; 8] = [2, 2, 2, 1, 2, 0, 1, 0];
const COUNTS: [u8; 8] = [0, 1, 1, 2, 2, 2, 3, 3];
const CHILDREN: [Option<[u8; 2]>; 8] = [
    Some([1, 2]),
    Some([3, 4]),
    Some([4, 5]),
    None,
    Some([6, 7]),
    None,
    None,
    None,
];
const POSITIVE: [[u64; 2]; 8] = [
    [1, 2],
    [3, 8],
    [5, 8],
    [3, 10],
    [1, 2],
    [7, 10],
    [3, 8],
    [5, 8],
];

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum HcsnThreeStepErrorV1 {
    Bytes,
    Document,
    Binding(&'static str),
    State,
    Observation,
}
impl std::fmt::Display for HcsnThreeStepErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for HcsnThreeStepErrorV1 {}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnThreeStepPredictionV1 {
    pub head_digest: Digest32,
    pub state: u8,
    pub belief: [u64; 2],
    pub observation_count: u8,
    pub remaining_observations: u8,
    pub action: u8,
    pub value: [u64; 2],
    pub expected_steps: [u64; 2],
    pub success_probability: [u64; 2],
    pub positive_observation: [u64; 2],
    pub children: Option<[u8; 2]>,
}

/// Exact supplied-law comparison, not an empirical evaluation receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnStoppingInitialComparisonV1 {
    pub candidate_digest: Digest32,
    pub baseline_digest: Digest32,
    pub objective_digest: Digest32,
    pub initial_belief: [u64; 2],
    pub observation_cost: [u64; 2],
    pub candidate_value: [u64; 2],
    pub baseline_value: [u64; 2],
    pub difference: [i64; 2],
}

pub struct HcsnThreeStepStoppingHeadV1 {
    digest: Digest32,
    objective: Digest32,
    domain: Digest32,
    document: Document,
}

impl HcsnThreeStepStoppingHeadV1 {
    pub fn load(bytes: &[u8], selected: Digest32) -> Result<Self, HcsnThreeStepErrorV1> {
        if bytes.is_empty()
            || bytes.len() > 16_384
            || selected.is_zero()
            || Digest32::of_bytes(bytes) != selected
        {
            return Err(HcsnThreeStepErrorV1::Bytes);
        }
        let document: Document =
            serde_json::from_slice(bytes).map_err(|_| HcsnThreeStepErrorV1::Document)?;
        if serde_json::to_vec(&document).map_err(|_| HcsnThreeStepErrorV1::Document)? != bytes {
            return Err(HcsnThreeStepErrorV1::Document);
        }
        validate(&document)?;
        let objective = Digest32::of_bytes(
            &serde_json::to_vec(&document.objective).map_err(|_| HcsnThreeStepErrorV1::Document)?,
        );
        let domain_bytes = serde_json::to_vec(&(
            &document.initial_domain,
            document.observation_count,
            &document.policy,
        ))
        .map_err(|_| HcsnThreeStepErrorV1::Document)?;
        let domain = Digest32::of_parts(&[b"hepta.hcsn-three-step.domain.v1\0", &domain_bytes]);
        Ok(Self {
            digest: selected,
            objective,
            domain,
            document,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn objective_digest(&self) -> Digest32 {
        self.objective
    }
    pub fn domain_digest(&self) -> Digest32 {
        self.domain
    }

    pub fn query(&self, state: u8) -> Result<HcsnThreeStepPredictionV1, HcsnThreeStepErrorV1> {
        let i = usize::from(state);
        if i >= 8 {
            return Err(HcsnThreeStepErrorV1::State);
        }
        let d = &self.document;
        Ok(HcsnThreeStepPredictionV1 {
            head_digest: self.digest,
            state,
            belief: d.initial_domain.beliefs[i],
            observation_count: d.observation_count[i],
            remaining_observations: 3 - d.observation_count[i],
            action: d.actions[i],
            value: [d.value.numerators[i], d.value.denominator],
            expected_steps: [d.expected_steps.numerators[i], d.expected_steps.denominator],
            success_probability: [
                d.success_probability.numerators[i],
                d.success_probability.denominator,
            ],
            positive_observation: d.positive_observation[i],
            children: d.children[i],
        })
    }

    /// Pure state advance; the caller must independently establish observation provenance.
    pub fn advance(&self, state: u8, observation: i8) -> Result<u8, HcsnThreeStepErrorV1> {
        let children = self
            .query(state)?
            .children
            .ok_or(HcsnThreeStepErrorV1::State)?;
        match observation {
            -1 => Ok(children[0]),
            1 => Ok(children[1]),
            _ => Err(HcsnThreeStepErrorV1::Observation),
        }
    }

    /// Both decoders bind the same fixed observation law. Requiring the exact
    /// objective digest also prevents changing c or the reward/horizon contract.
    pub fn compare_initial(
        &self,
        candidate: &HcsnLatticeStoppingHeadV1,
    ) -> Result<HcsnStoppingInitialComparisonV1, HcsnThreeStepErrorV1> {
        use HcsnThreeStepErrorV1::Binding;
        if self.objective != candidate.objective_digest() {
            return Err(Binding("objective differs"));
        }
        let c = candidate
            .query(3)
            .map_err(|_| Binding("candidate initial state"))?;
        let b = self.query(0)?;
        if c.belief != b.belief {
            return Err(Binding("initial belief differs"));
        }
        let num = i128::from(c.value[0]) * i128::from(b.value[1])
            - i128::from(b.value[0]) * i128::from(c.value[1]);
        let den = i128::from(c.value[1]) * i128::from(b.value[1]);
        let mut x = num.unsigned_abs();
        let mut y = den as u128;
        while y != 0 {
            (x, y) = (y, x % y);
        }
        let factor = i128::try_from(x).map_err(|_| Binding("comparison fraction"))?;
        let difference = [
            i64::try_from(num / factor).map_err(|_| Binding("comparison numerator"))?,
            i64::try_from(den / factor).map_err(|_| Binding("comparison denominator"))?,
        ];
        Ok(HcsnStoppingInitialComparisonV1 {
            candidate_digest: c.head_digest,
            baseline_digest: b.head_digest,
            objective_digest: self.objective,
            initial_belief: b.belief,
            observation_cost: [1, 64],
            candidate_value: c.value,
            baseline_value: b.value,
            difference,
        })
    }
}

// The denominators, probabilities and offsets below are fixed small constants.
// Even rejected u64 numerators multiplied by these factors fit in i128.
fn satisfies(
    numbers: &[u64; 8],
    denominator: u64,
    i: usize,
    children: [u8; 2],
    q: [u64; 2],
    offset: [i64; 2],
) -> bool {
    let [qn, qd] = q.map(i128::from);
    let [on, od] = offset.map(i128::from);
    i128::from(numbers[i]) * qd * od
        == ((qd - qn) * i128::from(numbers[usize::from(children[0])])
            + qn * i128::from(numbers[usize::from(children[1])]))
            * od
            + on * i128::from(denominator) * qd
}

fn validate(d: &Document) -> Result<(), HcsnThreeStepErrorV1> {
    use HcsnThreeStepErrorV1::Binding;
    if d.schema != "hepta.hcsn-three-step-stopping-head.v1"
        || d.scope
            != "directly authored three-observation baseline for the same unbounded objective"
        || d.action_labels != ["predict_state_0", "predict_state_1", "observe"]
        || d.actions != ACTIONS
        || d.children != CHILDREN
        || d.observation_count != COUNTS
        || d.positive_observation != POSITIVE
        || d.policy.family != "optimal-at-most-three-observations"
        || d.policy.maximum_observations != 3
        || d.tie_rule != "terminal before observation"
    {
        return Err(Binding("family or observation clock"));
    }
    let domain = &d.initial_domain;
    if domain.beliefs != BELIEFS
        || domain.initial_state != 0
        || domain.arbitrary_other_state != "reject"
        || domain.zero_total != "reject"
    {
        return Err(Binding("clocked state domain"));
    }
    if d.dynamics.conditional_observation_law != "iid given fixed hidden binary state"
        || d.dynamics.emission_correct != [3, 4]
        || d.dynamics.transition_hazard != [0, 1]
    {
        return Err(Binding("dynamics"));
    }
    let o = &d.objective;
    if o.action_cost != [0, 0]
        || o.discount != [1, 1]
        || o.horizon != "unbounded with finite expected stopping"
        || o.observation_cost != [1, 64]
        || !o.terminal_required
        || o.utility != [[1, 0], [0, 1]]
    {
        return Err(Binding("unchanged long-run objective"));
    }
    if d.value.denominator != 2560
        || d.expected_steps.denominator != 8
        || d.success_probability.denominator != 160
    {
        return Err(Binding("canonical value scales"));
    }
    for i in 0..8 {
        if let Some(children) = d.children[i] {
            if !satisfies(
                &d.value.numerators,
                2560,
                i,
                children,
                POSITIVE[i],
                [-1, 64],
            ) || !satisfies(
                &d.expected_steps.numerators,
                8,
                i,
                children,
                POSITIVE[i],
                [1, 1],
            ) || !satisfies(
                &d.success_probability.numerators,
                160,
                i,
                children,
                POSITIVE[i],
                [0, 1],
            ) {
                return Err(Binding("exact policy equations"));
            }
        } else {
            let [p, den] = BELIEFS[i];
            let success = if ACTIONS[i] == 0 { p } else { den - p };
            if u128::from(d.value.numerators[i]) * u128::from(den) != u128::from(success) * 2560
                || u128::from(d.success_probability.numerators[i]) * u128::from(den)
                    != u128::from(success) * 160
                || d.expected_steps.numerators[i] != 0
            {
                return Err(Binding("terminal value"));
            }
        }
    }
    Ok(())
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Document {
    action_labels: [String; 3],
    actions: [u8; 8],
    children: [Option<[u8; 2]>; 8],
    dynamics: Dynamics,
    expected_steps: Values,
    initial_domain: Domain,
    objective: Objective,
    observation_count: [u8; 8],
    policy: Policy,
    positive_observation: [[u64; 2]; 8],
    schema: String,
    scope: String,
    success_probability: Values,
    tie_rule: String,
    value: Values,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Dynamics {
    conditional_observation_law: String,
    emission_correct: [u64; 2],
    transition_hazard: [u64; 2],
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Values {
    denominator: u64,
    numerators: [u64; 8],
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Domain {
    arbitrary_other_state: String,
    beliefs: [[u64; 2]; 8],
    initial_state: u8,
    zero_total: String,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Objective {
    action_cost: [u64; 2],
    discount: [u64; 2],
    horizon: String,
    observation_cost: [u64; 2],
    terminal_required: bool,
    utility: [[u64; 2]; 2],
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Policy {
    family: String,
    maximum_observations: u8,
}

#[cfg(test)]
#[path = "hcsn_three_step_stopping_tests.rs"]
mod tests;
