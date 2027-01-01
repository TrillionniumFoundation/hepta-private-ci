//! Exact, directly authored stopping parameters for one declared binary law.
//! Loading proves the complete typed parameter contract, not training, task
//! admission, real observation provenance or authority to perform an action.

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

const MAX_BYTES: usize = 16_384;
const SCHEMA: &str = "hepta.hcsn-lattice-stopping-head.v1";
const BELIEFS: [[u64; 2]; 9] = [
    [1, 28],
    [1, 10],
    [1, 4],
    [1, 2],
    [3, 4],
    [9, 10],
    [27, 28],
    [1, 1],
    [0, 1],
];
const ACTIONS: [u8; 9] = [1, 2, 2, 2, 2, 2, 0, 0, 1];
const STEPS: [u64; 9] = [0, 83, 160, 195, 160, 83, 0, 0, 0];
const SUCCESS: [u64; 9] = [27, 27, 27, 27, 27, 27, 27, 28, 28];
const PLUS: [[u64; 2]; 9] = [
    [15, 56],
    [3, 10],
    [3, 8],
    [1, 2],
    [5, 8],
    [7, 10],
    [41, 56],
    [3, 4],
    [1, 4],
];

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum HcsnLatticeErrorV1 {
    Bytes,
    Document,
    Binding(&'static str),
    State,
    Observation,
}
impl std::fmt::Display for HcsnLatticeErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for HcsnLatticeErrorV1 {}

/// The state is an explicit member of the model's nine-state belief domain.
/// Observation time is a count of observations, never elapsed wall-clock time.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLatticePredictionV1 {
    pub head_digest: Digest32,
    pub state: u8,
    pub belief: [u64; 2],
    pub action: u8,
    pub value: [u64; 2],
    pub expected_steps: [u64; 2],
    pub success_probability: [u64; 2],
    pub positive_observation: [u64; 2],
    pub children: Option<[u8; 2]>,
}

pub struct HcsnLatticeStoppingHeadV1 {
    digest: Digest32,
    objective: Digest32,
    domain: Digest32,
    document: Document,
}

impl HcsnLatticeStoppingHeadV1 {
    pub fn load(bytes: &[u8], selected: Digest32) -> Result<Self, HcsnLatticeErrorV1> {
        if bytes.is_empty()
            || bytes.len() > MAX_BYTES
            || selected.is_zero()
            || Digest32::of_bytes(bytes) != selected
        {
            return Err(HcsnLatticeErrorV1::Bytes);
        }
        let document: Document =
            serde_json::from_slice(bytes).map_err(|_| HcsnLatticeErrorV1::Document)?;
        // Struct field order is the canonical sorted JSON contract. This also
        // rejects whitespace variants; Deserialize rejects duplicate keys.
        if serde_json::to_vec(&document).map_err(|_| HcsnLatticeErrorV1::Document)? != bytes {
            return Err(HcsnLatticeErrorV1::Document);
        }
        validate(&document)?;
        let objective = Digest32::of_bytes(
            &serde_json::to_vec(&document.objective).map_err(|_| HcsnLatticeErrorV1::Document)?,
        );
        let domain = Digest32::of_bytes(
            &serde_json::to_vec(&document.initial_domain)
                .map_err(|_| HcsnLatticeErrorV1::Document)?,
        );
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

    pub fn query(&self, state: u8) -> Result<HcsnLatticePredictionV1, HcsnLatticeErrorV1> {
        let i = usize::from(state);
        if i >= 9 {
            return Err(HcsnLatticeErrorV1::State);
        }
        let d = &self.document;
        Ok(HcsnLatticePredictionV1 {
            head_digest: self.digest,
            state,
            belief: d.initial_domain.beliefs[i],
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

    /// Advance only an interior state using an explicit observation symbol.
    /// This pure transition does not attest that the observation occurred.
    pub fn advance(&self, state: u8, observation: i8) -> Result<u8, HcsnLatticeErrorV1> {
        let children = self
            .query(state)?
            .children
            .ok_or(HcsnLatticeErrorV1::State)?;
        match observation {
            -1 => Ok(children[0]),
            1 => Ok(children[1]),
            _ => Err(HcsnLatticeErrorV1::Observation),
        }
    }
}

fn gcd(mut a: u128, mut b: u128) -> u128 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a
}

fn validate(d: &Document) -> Result<(), HcsnLatticeErrorV1> {
    use HcsnLatticeErrorV1::Binding;
    if d.schema != SCHEMA
        || d.scope
            != "directly authored finite-state optimal stopping head; not a general foundation model"
        || d.action_labels != ["predict_state_0", "predict_state_1", "observe"]
        || d.actions != ACTIONS
        || d.positive_observation != PLUS
        || d.tie_rule != "terminal before observation"
        || d.cost_region.lower_inclusive != [27, 2564]
        || d.cost_region.upper_exclusive != [9, 332]
    {
        return Err(Binding("family"));
    }
    let domain = &d.initial_domain;
    if domain.beliefs != BELIEFS
        || domain.maximum_mass_bits != 4096
        || domain.arbitrary_other_belief != "reject"
        || domain.zero_total != "reject"
    {
        return Err(Binding("belief domain"));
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
        || !o.terminal_required
        || o.utility != [[1, 0], [0, 1]]
    {
        return Err(Binding("objective or observation clock"));
    }
    let [n, den] = o.observation_cost.map(u128::from);
    if den == 0
        || n > u128::from(u32::MAX)
        || den > u128::from(u32::MAX)
        || gcd(n, den) != 1
        || n * 2564 < 27 * den
        || n * 332 >= 9 * den
    {
        return Err(Binding("canonical cost or proved policy region"));
    }
    if d.expected_steps.numerators != STEPS
        || d.expected_steps.denominator != 35
        || d.success_probability.numerators != SUCCESS
        || d.success_probability.denominator != 28
    {
        return Err(Binding("exact stopping law"));
    }
    let mut fractions = [(0_u128, 1_u128); 9];
    let mut common = 1;
    for i in 0..9 {
        let expected = if ACTIONS[i] == 2 {
            Some([(i - 1) as u8, (i + 1) as u8])
        } else {
            None
        };
        if d.children[i] != expected {
            return Err(Binding("state transition"));
        }
        // All factors are bounded u32 costs and fixed small constants. The
        // reduced denominators divide 140*den; their LCM fits in u64.
        let num = (u128::from(SUCCESS[i]) * 5 * den)
            .checked_sub(4 * n * u128::from(STEPS[i]))
            .ok_or(Binding("value"))?;
        let denom = 140 * den;
        let factor = gcd(num, denom);
        fractions[i] = (num / factor, denom / factor);
        common = common / gcd(common, fractions[i].1) * fractions[i].1;
    }
    if u128::from(d.value.denominator) != common
        || fractions
            .iter()
            .enumerate()
            .any(|(i, (n, den))| u128::from(d.value.numerators[i]) != n * (common / den))
    {
        return Err(Binding("canonical affine value parameters"));
    }
    Ok(())
}

// Field order is intentionally the complete canonical JSON order.
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Document {
    action_labels: [String; 3],
    actions: [u8; 9],
    children: [Option<[u8; 2]>; 9],
    cost_region: CostRegion,
    dynamics: Dynamics,
    expected_steps: Values,
    initial_domain: Domain,
    objective: Objective,
    positive_observation: [[u64; 2]; 9],
    schema: String,
    scope: String,
    success_probability: Values,
    tie_rule: String,
    value: Values,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CostRegion {
    lower_inclusive: [u64; 2],
    upper_exclusive: [u64; 2],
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
    numerators: [u64; 9],
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Domain {
    arbitrary_other_belief: String,
    beliefs: [[u64; 2]; 9],
    maximum_mass_bits: u64,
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

#[cfg(test)]
#[path = "hcsn_lattice_stopping_tests.rs"]
mod tests;
