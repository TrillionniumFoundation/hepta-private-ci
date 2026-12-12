//! Small, authority-free certificate profiles over exact signed Q32 inputs.
//!
//! No I/O, hashing, parameter mutation, F64 conversion, optimizer or DP solve.
//! Reference objects must be independently authenticated by the owner. Comparing
//! their digests here does not authenticate an external law or checkpoint.
//! Only the clipped single-successor profile reproduces the existing recursive
//! utility arithmetic. The transient/rate profiles are distinct exact-dyadic
//! mathematical operators: they do not round every matrix product to Q32.

use std::collections::{BTreeSet, VecDeque};

pub type Q32 = i64;
pub type Digest = [u8; 32];
pub const ONE: Q32 = 1_i64 << 32;
const SCALE: i128 = 1_i128 << 32;
const HALF: i128 = SCALE / 2;
pub const MAX_STATES: usize = 16_384;
pub const MAX_ACTIONS_PER_STATE: usize = 16;
pub const MAX_TOTAL_ACTIONS: usize = 262_144;
pub const MAX_TOTAL_EDGES: usize = 1_048_576;
pub const MAX_AXES: usize = 8;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Profile {
    ClippedSingleSuccessorDagV1,
    ExactDyadicRatioV1,
    ExactDyadicTransientV1,
    ExactDyadicIrreducibleRateV1,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Binding {
    pub profile: Profile,
    pub objective: Digest,
    pub reference_law: Digest,
    pub units: Digest,
    pub source_profile: Digest,
    pub external_outcome: Digest,
    /// Complete ordered identities, not a caller-supplied count alone.
    pub states: Vec<Digest>,
    pub parent_checkpoint: Option<Digest>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ProposalBinding {
    pub reference: Binding,
    /// An ID is not a parsed/verified checkpoint. None is explicitly UNBOUND.
    pub candidate_checkpoint: Option<Digest>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ModelScope {
    Unbound,
    OwnerSuppliedIdentitiesOnly,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Error {
    BindingMismatch,
    MissingDigest,
    WrongProfile,
    Extent(&'static str),
    Duplicate(&'static str),
    Invalid(&'static str),
    Arithmetic(&'static str),
    CyclicDag,
    PolicyAction { state: usize },
    ValueEquation { state: usize, baseline: bool },
}

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Work {
    pub checked_i128_products: u64,
    pub checked_i128_sums: u64,
    pub checked_i128_differences: u64,
    pub q32_rne_products: u64,
    pub clip_operations: u64,
    pub action_rows: u64,
    pub edge_terms: u64,
    pub hard_guard_checks: u64,
    pub baseline_value_equations: u64,
    pub candidate_value_equations: u64,
    pub dag_edges: u64,
    pub connectivity_edges: u64,
    pub ratio_rows: u64,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Failure {
    pub error: Error,
    /// Observed work before the known failure; arithmetic counters include the
    /// checked operation that refused overflow. This is not a CPU cost claim.
    pub observed_work_prefix: Work,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Verified<T> {
    pub report: T,
    pub work: Work,
}

pub type Verification<T> = Result<Verified<T>, Failure>;
type Answer<T> = Result<T, Error>;

fn tick(counter: &mut u64) -> Answer<()> {
    *counter = counter.checked_add(1).ok_or(Error::Arithmetic("counter"))?;
    Ok(())
}

pub(crate) fn add128(a: i128, b: i128, work: &mut Work) -> Answer<i128> {
    tick(&mut work.checked_i128_sums)?;
    a.checked_add(b).ok_or(Error::Arithmetic("i128 addition"))
}

pub(crate) fn sub128(a: i128, b: i128, work: &mut Work) -> Answer<i128> {
    tick(&mut work.checked_i128_differences)?;
    a.checked_sub(b).ok_or(Error::Arithmetic("i128 subtraction"))
}

pub(crate) fn mul128(a: i128, b: i128, work: &mut Work) -> Answer<i128> {
    tick(&mut work.checked_i128_products)?;
    a.checked_mul(b).ok_or(Error::Arithmetic("i128 multiplication"))
}

/// Exact transcription of the sign/magnitude nearest-even rule in the pinned
/// hepta-ndu fixed.rs; additionally all i128 arithmetic is explicitly checked.
pub fn mul_q32_nearest_even(left: Q32, right: Q32, work: &mut Work) -> Answer<Q32> {
    tick(&mut work.q32_rne_products)?;
    let product = mul128(i128::from(left), i128::from(right), work)?;
    let magnitude = product.checked_abs().ok_or(Error::Arithmetic("abs"))?;
    let mut quotient = magnitude / SCALE;
    let remainder = magnitude % SCALE;
    if remainder > HALF || (remainder == HALF && quotient % 2 == 1) {
        quotient = add128(quotient, 1, work)?;
    }
    let signed = if product < 0 {
        quotient.checked_neg().ok_or(Error::Arithmetic("negation"))?
    } else {
        quotient
    };
    i64::try_from(signed).map_err(|_| Error::Arithmetic("Q32 result extent"))
}

fn complete<T>(work: Work, result: Answer<T>) -> Verification<T> {
    match result {
        Ok(report) => Ok(Verified { report, work }),
        Err(error) => Err(Failure { error, observed_work_prefix: work }),
    }
}

fn nonzero(d: &Digest) -> bool { d.iter().any(|b| *b != 0) }

fn binding(reference: &Binding, proposal: &ProposalBinding, profile: Profile) -> Answer<ModelScope> {
    if reference.profile != profile { return Err(Error::WrongProfile); }
    if proposal.reference != *reference { return Err(Error::BindingMismatch); }
    for d in [&reference.objective, &reference.reference_law, &reference.units,
              &reference.source_profile, &reference.external_outcome] {
        if !nonzero(d) { return Err(Error::MissingDigest); }
    }
    if reference.states.is_empty() || reference.states.len() > MAX_STATES {
        return Err(Error::Extent("states"));
    }
    let mut seen = BTreeSet::new();
    for id in &reference.states {
        if !nonzero(id) { return Err(Error::MissingDigest); }
        if !seen.insert(*id) { return Err(Error::Duplicate("state identity")); }
    }
    for id in [reference.parent_checkpoint, proposal.candidate_checkpoint].into_iter().flatten() {
        if !nonzero(&id) { return Err(Error::MissingDigest); }
    }
    Ok(if reference.parent_checkpoint.is_some() && proposal.candidate_checkpoint.is_some() {
        ModelScope::OwnerSuppliedIdentitiesOnly
    } else {
        ModelScope::Unbound
    })
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AxisKind { Risk, Resource }

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct HardGuard {
    pub axis: Digest,
    pub kind: AxisKind,
    /// These are independently supplied per-action gates, not automatically
    /// cumulative policy-risk or CVaR certificates.
    pub maximum: Q32,
}

fn validate_guards(guards: &[HardGuard]) -> Answer<()> {
    if guards.len() > MAX_AXES { return Err(Error::Extent("hard guards")); }
    let mut ids = BTreeSet::new();
    for g in guards {
        if !nonzero(&g.axis) { return Err(Error::MissingDigest); }
        if !ids.insert(g.axis) { return Err(Error::Duplicate("hard guard axis")); }
        if g.maximum < 0 { return Err(Error::Invalid("negative guard ceiling")); }
    }
    Ok(())
}

fn guard_slacks(guards: &[HardGuard], values: &[Q32], work: &mut Work) -> Answer<Vec<i128>> {
    if guards.len() != values.len() { return Err(Error::Extent("guard values")); }
    let mut out = Vec::with_capacity(values.len());
    for (g, value) in guards.iter().zip(values) {
        if *value < 0 { return Err(Error::Invalid("negative guard value")); }
        tick(&mut work.hard_guard_checks)?;
        out.push(sub128(i128::from(g.maximum), i128::from(*value), work)?);
    }
    Ok(out)
}

fn roots_valid(roots: &[usize], n: usize) -> Answer<()> {
    if roots.is_empty() || roots.len() > n { return Err(Error::Extent("roots")); }
    let mut seen = BTreeSet::new();
    for root in roots {
        if *root >= n { return Err(Error::Invalid("root index")); }
        if !seen.insert(*root) { return Err(Error::Duplicate("root")); }
    }
    Ok(())
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DiscountedNext { pub state: usize, pub discount: Q32 }

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DagAction {
    pub id: u32,
    pub instant: Q32,
    pub next: Option<DiscountedNext>,
    pub hard_values: Vec<Q32>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DagState {
    /// A true boundary has no actions. Nonboundary states have legal actions.
    pub terminal: Option<Q32>,
    pub actions: Vec<DagAction>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DagPolicyValues {
    /// None exactly at terminal boundary states; otherwise a declared action ID.
    pub actions: Vec<Option<u32>>,
    pub values: Vec<Q32>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RootGate { ReportOnly, StrictEveryRoot, NondecreasingAndSomeStrict }

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DagReference {
    pub binding: Binding,
    pub lower: Q32,
    pub upper: Q32,
    pub states: Vec<DagState>,
    pub baseline: DagPolicyValues,
    /// Frozen by the reference owner; the model proposal cannot lower it.
    pub required_floor: Vec<Q32>,
    pub roots: Vec<usize>,
    pub root_gate: RootGate,
    pub hard_guards: Vec<HardGuard>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DagActionResidual {
    pub state: usize,
    pub action: u32,
    pub floor_backup: Q32,
    /// Raw Q32 difference; denominator 2^32.
    pub floor_slack_raw: i128,
    pub guard_slacks_raw: Vec<i128>,
    pub allowed: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RootComparison {
    pub state: usize,
    pub baseline: Q32,
    pub candidate: Q32,
    pub gain_raw: i128,
    pub strictly_improved: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DagActual {
    pub values: Vec<Q32>,
    pub actions: Vec<Option<u32>>,
    pub floor_actions_realized: bool,
    pub actual_all_states_at_least_floor: bool,
    pub actual_all_states_retained: bool,
    pub actual_selected_hard_guards_pass: bool,
    pub roots: Vec<RootComparison>,
    pub actual_root_gate_pass: bool,
    /// Independent exact value result, even if a sufficient floor action fails.
    pub actual_retention_and_root_gate_pass: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DagReport {
    pub binding: Binding,
    pub model_scope: ModelScope,
    pub topological_order: Vec<usize>,
    pub terminal_floor_slacks_raw: Vec<(usize, i128)>,
    pub action_residuals: Vec<DagActionResidual>,
    pub allowed_actions: Vec<Vec<u32>>,
    pub every_state_has_floor_action_or_boundary: bool,
    pub actual: Option<DagActual>,
}

fn dag_backup(a: &DagAction, values: &[Q32], lower: Q32, upper: Q32, work: &mut Work) -> Answer<Q32> {
    let continuation = if let Some(edge) = &a.next {
        let value = *values.get(edge.state).ok_or(Error::Invalid("successor"))?;
        mul_q32_nearest_even(edge.discount, value, work)?
    } else { 0 };
    let sum = add128(i128::from(a.instant), i128::from(continuation), work)?;
    tick(&mut work.clip_operations)?;
    i64::try_from(sum.clamp(i128::from(lower), i128::from(upper)))
        .map_err(|_| Error::Arithmetic("clipped Q32"))
}

fn validate_dag(reference: &DagReference, work: &mut Work) -> Answer<Vec<usize>> {
    let n = reference.binding.states.len();
    if reference.states.len() != n || reference.required_floor.len() != n {
        return Err(Error::Extent("DAG state vectors"));
    }
    if reference.lower >= reference.upper { return Err(Error::Invalid("clip bounds")); }
    roots_valid(&reference.roots, n)?;
    validate_guards(&reference.hard_guards)?;
    let mut incoming = vec![0_usize; n];
    let mut outgoing = vec![Vec::new(); n];
    let mut action_count = 0_usize;
    for (i, s) in reference.states.iter().enumerate() {
        if let Some(value) = s.terminal {
            if !s.actions.is_empty() || value < reference.lower || value > reference.upper {
                return Err(Error::Invalid("terminal boundary"));
            }
        } else if s.actions.is_empty() || s.actions.len() > MAX_ACTIONS_PER_STATE {
            return Err(Error::Extent("DAG legal actions"));
        }
        if reference.required_floor[i] < reference.lower || reference.required_floor[i] > reference.upper {
            return Err(Error::Invalid("DAG floor outside registered bounds"));
        }
        let mut ids = BTreeSet::new();
        for a in &s.actions {
            action_count = action_count.checked_add(1).ok_or(Error::Arithmetic("action count"))?;
            if action_count > MAX_TOTAL_ACTIONS { return Err(Error::Extent("total actions")); }
            if !ids.insert(a.id) { return Err(Error::Duplicate("action ID")); }
            if a.instant < reference.lower || a.instant > reference.upper {
                return Err(Error::Invalid("instant outside original path bounds"));
            }
            if a.hard_values.len() != reference.hard_guards.len() || a.hard_values.iter().any(|v| *v < 0) {
                return Err(Error::Invalid("DAG guard domain"));
            }
            if let Some(e) = &a.next {
                if e.state >= n || e.discount < 0 || e.discount > ONE {
                    return Err(Error::Invalid("discounted successor"));
                }
                incoming[e.state] = incoming[e.state].checked_add(1).ok_or(Error::Arithmetic("indegree"))?;
                outgoing[i].push(e.state);
                tick(&mut work.dag_edges)?;
            }
        }
    }
    let mut queue = VecDeque::new();
    for (i, d) in incoming.iter().enumerate() { if *d == 0 { queue.push_back(i); } }
    let mut order = Vec::with_capacity(n);
    while let Some(i) = queue.pop_front() {
        order.push(i);
        for child in &outgoing[i] {
            incoming[*child] = incoming[*child].checked_sub(1).ok_or(Error::Arithmetic("indegree removal"))?;
            if incoming[*child] == 0 { queue.push_back(*child); }
        }
    }
    if order.len() != n { return Err(Error::CyclicDag); }
    Ok(order)
}

fn dag_policy_check(reference: &DagReference, policy: &DagPolicyValues, baseline: bool, work: &mut Work) -> Answer<()> {
    let n = reference.states.len();
    if policy.actions.len() != n || policy.values.len() != n {
        return Err(Error::Extent("policy vectors"));
    }
    for (i, s) in reference.states.iter().enumerate() {
        if policy.values[i] < reference.lower || policy.values[i] > reference.upper {
            return Err(Error::Invalid("value outside clip range"));
        }
        let expected = if let Some(t) = s.terminal {
            if policy.actions[i].is_some() { return Err(Error::PolicyAction { state: i }); }
            t
        } else {
            let id = policy.actions[i].ok_or(Error::PolicyAction { state: i })?;
            let a = s.actions.iter().find(|a| a.id == id).ok_or(Error::PolicyAction { state: i })?;
            dag_backup(a, &policy.values, reference.lower, reference.upper, work)?
        };
        if baseline { tick(&mut work.baseline_value_equations)?; }
        else { tick(&mut work.candidate_value_equations)?; }
        if expected != policy.values[i] { return Err(Error::ValueEquation { state: i, baseline }); }
    }
    Ok(())
}

/// Compiles every action residual and, if supplied, verifies all candidate
/// values by local equalities plus the independently checked full DAG.
/// There is no reverse value DP here and no inference from a positive instant
/// reward alone: strict roots use the verified final Q32 value words.
pub fn verify_and_compile_dag(reference: &DagReference, proposal: &ProposalBinding, candidate: Option<&DagPolicyValues>) -> Verification<DagReport> {
    let mut work = Work::default();
    let result = (|| {
        let model_scope = binding(&reference.binding, proposal, Profile::ClippedSingleSuccessorDagV1)?;
        let order = validate_dag(reference, &mut work)?;
        dag_policy_check(reference, &reference.baseline, true, &mut work)?;
        let n = reference.states.len();
        let mut allowed = vec![Vec::new(); n];
        let mut terminal_slacks = Vec::new();
        let mut residuals = Vec::new();
        let mut row_offsets = Vec::with_capacity(n + 1);
        let mut complete_floor = true;
        for (i, s) in reference.states.iter().enumerate() {
            row_offsets.push(residuals.len());
            if let Some(t) = s.terminal {
                let slack = sub128(i128::from(t), i128::from(reference.required_floor[i]), &mut work)?;
                complete_floor &= slack >= 0;
                terminal_slacks.push((i, slack));
            }
            for a in &s.actions {
                tick(&mut work.action_rows)?;
                let value = dag_backup(a, &reference.required_floor, reference.lower, reference.upper, &mut work)?;
                let slack = sub128(i128::from(value), i128::from(reference.required_floor[i]), &mut work)?;
                let hard = guard_slacks(&reference.hard_guards, &a.hard_values, &mut work)?;
                let good = slack >= 0 && hard.iter().all(|x| *x >= 0);
                if good { allowed[i].push(a.id); }
                residuals.push(DagActionResidual { state: i, action: a.id, floor_backup: value,
                    floor_slack_raw: slack, guard_slacks_raw: hard, allowed: good });
            }
            if s.terminal.is_none() && allowed[i].is_empty() { complete_floor = false; }
        }
        row_offsets.push(residuals.len());
        let actual = if let Some(c) = candidate {
            dag_policy_check(reference, c, false, &mut work)?;
            let mut floor_actions = terminal_slacks.iter().all(|(_, v)| *v >= 0);
            let mut selected_hard = true;
            for (i, a) in c.actions.iter().enumerate() {
                if let Some(id) = a {
                    floor_actions &= allowed[i].contains(id);
                    let r = residuals[row_offsets[i]..row_offsets[i + 1]].iter().find(|r| r.action == *id)
                        .ok_or(Error::PolicyAction { state: i })?;
                    selected_hard &= r.guard_slacks_raw.iter().all(|v| *v >= 0);
                }
            }
            let retained = c.values.iter().zip(&reference.baseline.values).all(|(c, b)| c >= b);
            let at_least_floor = c.values.iter().zip(&reference.required_floor).all(|(c, f)| c >= f);
            let mut roots = Vec::new();
            for i in &reference.roots {
                let gain = sub128(i128::from(c.values[*i]), i128::from(reference.baseline.values[*i]), &mut work)?;
                roots.push(RootComparison { state: *i, baseline: reference.baseline.values[*i],
                    candidate: c.values[*i], gain_raw: gain, strictly_improved: gain > 0 });
            }
            let root_pass = match reference.root_gate {
                RootGate::ReportOnly => true,
                RootGate::StrictEveryRoot => roots.iter().all(|r| r.gain_raw > 0),
                RootGate::NondecreasingAndSomeStrict => roots.iter().all(|r| r.gain_raw >= 0)
                    && roots.iter().any(|r| r.gain_raw > 0),
            };
            if floor_actions && !at_least_floor { return Err(Error::Invalid("subsolution implication")); }
            Some(DagActual { values: c.values.clone(), actions: c.actions.clone(),
                floor_actions_realized: floor_actions, actual_all_states_at_least_floor: at_least_floor,
                actual_all_states_retained: retained, actual_selected_hard_guards_pass: selected_hard,
                roots, actual_root_gate_pass: root_pass,
                actual_retention_and_root_gate_pass: retained && selected_hard && root_pass })
        } else { None };
        Ok(DagReport { binding: reference.binding.clone(), model_scope, topological_order: order,
            terminal_floor_slacks_raw: terminal_slacks, action_residuals: residuals,
            allowed_actions: allowed, every_state_has_floor_action_or_boundary: complete_floor, actual })
    })();
    complete(work, result)
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RatioRow { pub candidate_id: u32, pub numerator: Q32, pub denominator: Q32 }

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RatioReference {
    pub binding: Binding,
    /// Exact threshold is threshold_numerator / threshold_denominator.
    /// A Q32 threshold rho is represented by (rho_raw, ONE).
    pub threshold_numerator: Q32,
    pub threshold_denominator: Q32,
    /// Externally observed quantities, never supplied as editable model scores.
    pub rows: Vec<RatioRow>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RatioResidual {
    pub candidate_id: u32,
    pub numerator: Q32,
    pub denominator: Q32,
    /// N*D_threshold - N_threshold*D, denominator 2^64.
    pub cross_product_slack: i128,
    pub at_least_threshold: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RatioReport {
    pub binding: Binding,
    pub model_scope: ModelScope,
    pub threshold_numerator: Q32,
    pub threshold_denominator: Q32,
    pub residuals: Vec<RatioResidual>,
    pub allowed_candidates: Vec<u32>,
}

pub fn verify_ratios(reference: &RatioReference, proposal: &ProposalBinding) -> Verification<RatioReport> {
    let mut work = Work::default();
    let result = (|| {
        let scope = binding(&reference.binding, proposal, Profile::ExactDyadicRatioV1)?;
        if reference.threshold_denominator <= 0 { return Err(Error::Invalid("threshold denominator")); }
        if reference.rows.is_empty() || reference.rows.len() > MAX_TOTAL_ACTIONS { return Err(Error::Extent("ratio rows")); }
        let mut ids = BTreeSet::new();
        let mut residuals = Vec::new();
        let mut allowed = Vec::new();
        for r in &reference.rows {
            if !ids.insert(r.candidate_id) { return Err(Error::Duplicate("ratio candidate")); }
            if r.denominator <= 0 { return Err(Error::Invalid("candidate denominator")); }
            tick(&mut work.ratio_rows)?;
            let left = mul128(i128::from(r.numerator), i128::from(reference.threshold_denominator), &mut work)?;
            let right = mul128(i128::from(reference.threshold_numerator), i128::from(r.denominator), &mut work)?;
            let slack = sub128(left, right, &mut work)?;
            if slack >= 0 { allowed.push(r.candidate_id); }
            residuals.push(RatioResidual { candidate_id: r.candidate_id, numerator: r.numerator,
                denominator: r.denominator, cross_product_slack: slack, at_least_threshold: slack >= 0 });
        }
        Ok(RatioReport { binding: reference.binding.clone(), model_scope: scope,
            threshold_numerator: reference.threshold_numerator, threshold_denominator: reference.threshold_denominator,
            residuals, allowed_candidates: allowed })
    })();
    complete(work, result)
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Edge { pub state: usize, pub weight: Q32 }

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct LinearAction {
    pub id: u32,
    pub reward: Q32,
    pub edges: Vec<Edge>,
    pub hard_values: Vec<Q32>,
}

fn validate_linear_rows(rows: &[Vec<LinearAction>], n: usize, guards: &[HardGuard]) -> Answer<()> {
    if rows.len() != n { return Err(Error::Extent("linear state rows")); }
    validate_guards(guards)?;
    let mut total_actions = 0_usize;
    let mut total_edges = 0_usize;
    for row in rows {
        if row.is_empty() || row.len() > MAX_ACTIONS_PER_STATE { return Err(Error::Extent("linear actions")); }
        let mut ids = BTreeSet::new();
        for a in row {
            total_actions = total_actions.checked_add(1).ok_or(Error::Arithmetic("actions"))?;
            total_edges = total_edges.checked_add(a.edges.len()).ok_or(Error::Arithmetic("edges"))?;
            if total_actions > MAX_TOTAL_ACTIONS || total_edges > MAX_TOTAL_EDGES { return Err(Error::Extent("linear input")); }
            if !ids.insert(a.id) { return Err(Error::Duplicate("linear action")); }
            if a.hard_values.len() != guards.len() || a.hard_values.iter().any(|v| *v < 0) {
                return Err(Error::Invalid("linear guard domain"));
            }
            for e in &a.edges {
                if e.state >= n || e.weight < 0 || e.weight > ONE { return Err(Error::Invalid("nonnegative Q32 edge")); }
            }
        }
    }
    Ok(())
}

fn dot_exact(edges: &[Edge], values: &[Q32], work: &mut Work) -> Answer<i128> {
    let mut total = 0_i128;
    for e in edges {
        tick(&mut work.edge_terms)?;
        let value = *values.get(e.state).ok_or(Error::Invalid("exact dot extent"))?;
        let product = mul128(i128::from(e.weight), i128::from(value), work)?;
        total = add128(total, product, work)?;
    }
    Ok(total)
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TransientReference {
    pub binding: Binding,
    pub rows: Vec<Vec<LinearAction>>,
    pub required_floor: Vec<Q32>,
    pub hard_guards: Vec<HardGuard>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TransientProposal {
    pub binding: ProposalBinding,
    pub positive_w: Vec<Q32>,
    pub kappa: Q32,
    pub selected_actions: Option<Vec<u32>>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TransientResidual {
    pub state: usize,
    pub action: u32,
    /// All exact linear slacks below have denominator 2^64.
    pub contraction_slack: i128,
    pub reward_floor_slack: i128,
    pub guard_slacks_raw: Vec<i128>,
    pub allowed: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TransientReport {
    pub binding: Binding,
    pub model_scope: ModelScope,
    pub positive_w: Vec<Q32>,
    pub kappa: Q32,
    pub required_floor: Vec<Q32>,
    pub residuals: Vec<TransientResidual>,
    pub allowed_actions: Vec<Vec<u32>>,
    pub all_states_nonempty: bool,
    pub selected_actions: Option<Vec<u32>>,
    pub selected_policy_certified: Option<bool>,
}

pub fn verify_and_compile_transient(reference: &TransientReference, proposal: &TransientProposal) -> Verification<TransientReport> {
    let mut work = Work::default();
    let result = (|| {
        let scope = binding(&reference.binding, &proposal.binding, Profile::ExactDyadicTransientV1)?;
        let n = reference.binding.states.len();
        validate_linear_rows(&reference.rows, n, &reference.hard_guards)?;
        if reference.required_floor.len() != n || proposal.positive_w.len() != n {
            return Err(Error::Extent("transient vectors"));
        }
        if proposal.positive_w.iter().any(|v| *v <= 0) || proposal.kappa < 0 || proposal.kappa >= ONE {
            return Err(Error::Invalid("strict positive w or kappa<1"));
        }
        let mut allowed = vec![Vec::new(); n];
        let mut residuals = Vec::new();
        for (i, row) in reference.rows.iter().enumerate() {
            for a in row {
                tick(&mut work.action_rows)?;
                let pw = dot_exact(&a.edges, &proposal.positive_w, &mut work)?;
                let kw = mul128(i128::from(proposal.kappa), i128::from(proposal.positive_w[i]), &mut work)?;
                let contraction = sub128(kw, pw, &mut work)?;
                let pl = dot_exact(&a.edges, &reference.required_floor, &mut work)?;
                let r = mul128(i128::from(a.reward), SCALE, &mut work)?;
                let l = mul128(i128::from(reference.required_floor[i]), SCALE, &mut work)?;
                let sum = add128(r, pl, &mut work)?;
                let reward = sub128(sum, l, &mut work)?;
                let hard = guard_slacks(&reference.hard_guards, &a.hard_values, &mut work)?;
                let good = contraction >= 0 && reward >= 0 && hard.iter().all(|v| *v >= 0);
                if good { allowed[i].push(a.id); }
                residuals.push(TransientResidual { state: i, action: a.id, contraction_slack: contraction,
                    reward_floor_slack: reward, guard_slacks_raw: hard, allowed: good });
            }
        }
        let selected_pass = if let Some(policy) = &proposal.selected_actions {
            if policy.len() != n { return Err(Error::Extent("transient policy")); }
            let mut pass = true;
            for (i, action) in policy.iter().enumerate() {
                if !reference.rows[i].iter().any(|a| a.id == *action) { return Err(Error::PolicyAction { state: i }); }
                pass &= allowed[i].contains(action);
            }
            Some(pass)
        } else { None };
        Ok(TransientReport { binding: reference.binding.clone(), model_scope: scope,
            positive_w: proposal.positive_w.clone(), kappa: proposal.kappa, required_floor: reference.required_floor.clone(),
            all_states_nonempty: allowed.iter().all(|v| !v.is_empty()), residuals, allowed_actions: allowed,
            selected_actions: proposal.selected_actions.clone(), selected_policy_certified: selected_pass })
    })();
    complete(work, result)
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RateAxis {
    pub axis: Digest,
    /// Risk is permitted here only when registered as an additive long-run rate.
    /// This is not a tail-risk, CVaR or general uncertainty certificate.
    pub kind: AxisKind,
    pub rate_ceiling: Q32,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RateAction {
    pub linear: LinearAction,
    /// This minimal profile uses a deterministic positive time per visit.
    /// General random holding-time laws require a separately bound profile.
    pub holding_time: Q32,
    pub additive_costs: Vec<Q32>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RateReference {
    pub binding: Binding,
    pub rows: Vec<Vec<RateAction>>,
    pub reward_rate_floor: Q32,
    pub axes: Vec<RateAxis>,
    pub hard_guards: Vec<HardGuard>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RateProposal {
    pub binding: ProposalBinding,
    pub reward_potential: Vec<Q32>,
    /// One complete potential vector per registered additive risk/resource axis.
    pub cost_potentials: Vec<Vec<Q32>>,
    pub selected_actions: Option<Vec<u32>>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RateResidual {
    pub state: usize,
    pub action: u32,
    pub reward_slack: i128,
    pub cost_slacks: Vec<i128>,
    pub guard_slacks_raw: Vec<i128>,
    pub allowed: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ConnectivityEdge { pub from: usize, pub to: usize, pub edge_index: usize, pub weight: Q32 }

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Connectivity {
    pub witness_root: usize,
    pub forward_reached: Vec<bool>,
    pub reverse_reached: Vec<bool>,
    pub forward_parent: Vec<Option<ConnectivityEdge>>,
    /// Parent in reverse traversal; the saved edge retains its original direction.
    pub reverse_parent: Vec<Option<ConnectivityEdge>>,
    pub strongly_connected: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RateReport {
    pub binding: Binding,
    pub model_scope: ModelScope,
    pub reward_rate_floor: Q32,
    pub axes: Vec<RateAxis>,
    pub reward_potential: Vec<Q32>,
    pub cost_potentials: Vec<Vec<Q32>>,
    pub residuals: Vec<RateResidual>,
    pub allowed_actions: Vec<Vec<u32>>,
    pub all_states_nonempty: bool,
    pub selected_actions: Option<Vec<u32>>,
    pub connectivity: Option<Connectivity>,
    /// Nonempty local sets alone DO NOT certify irreducibility of every policy.
    pub selected_policy_certified: Option<bool>,
}

fn selected_connectivity(rows: &[Vec<RateAction>], policy: &[u32], work: &mut Work) -> Answer<Connectivity> {
    let n = rows.len();
    if policy.len() != n { return Err(Error::Extent("rate policy")); }
    let mut forward = vec![Vec::new(); n];
    let mut reverse = vec![Vec::new(); n];
    for (i, row) in rows.iter().enumerate() {
        let action = row.iter().find(|a| a.linear.id == policy[i]).ok_or(Error::PolicyAction { state: i })?;
        for (j, e) in action.linear.edges.iter().enumerate() {
            if e.weight > 0 {
                let proof = ConnectivityEdge { from: i, to: e.state, edge_index: j, weight: e.weight };
                forward[i].push(proof.clone()); reverse[e.state].push(proof);
            }
        }
    }
    fn traverse(adj: &[Vec<ConnectivityEdge>], backwards: bool, work: &mut Work)
        -> Answer<(Vec<bool>, Vec<Option<ConnectivityEdge>>)> {
        let mut seen = vec![false; adj.len()];
        let mut parent = vec![None; adj.len()];
        let mut queue = VecDeque::new();
        seen[0] = true; queue.push_back(0);
        while let Some(i) = queue.pop_front() {
            for e in &adj[i] {
                tick(&mut work.connectivity_edges)?;
                let next = if backwards { e.from } else { e.to };
                if !seen[next] { seen[next] = true; parent[next] = Some(e.clone()); queue.push_back(next); }
            }
        }
        Ok((seen, parent))
    }
    let (fr, fp) = traverse(&forward, false, work)?;
    let (rr, rp) = traverse(&reverse, true, work)?;
    let strongly_connected = fr.iter().all(|x| *x) && rr.iter().all(|x| *x);
    Ok(Connectivity { witness_root: 0, forward_reached: fr, reverse_reached: rr,
        forward_parent: fp, reverse_parent: rp, strongly_connected })
}

pub fn verify_and_compile_rate(reference: &RateReference, proposal: &RateProposal) -> Verification<RateReport> {
    let mut work = Work::default();
    let result = (|| {
        let scope = binding(&reference.binding, &proposal.binding, Profile::ExactDyadicIrreducibleRateV1)?;
        let n = reference.binding.states.len();
        if reference.rows.len() != n || reference.axes.len() > MAX_AXES || proposal.reward_potential.len() != n
            || proposal.cost_potentials.len() != reference.axes.len()
            || proposal.cost_potentials.iter().any(|v| v.len() != n) {
            return Err(Error::Extent("rate vectors"));
        }
        validate_guards(&reference.hard_guards)?;
        let mut axis_ids = BTreeSet::new();
        for axis in &reference.axes {
            if !nonzero(&axis.axis) { return Err(Error::MissingDigest); }
            if !axis_ids.insert(axis.axis) { return Err(Error::Duplicate("rate axis")); }
            if axis.rate_ceiling < 0 { return Err(Error::Invalid("negative rate ceiling")); }
        }
        let mut total_actions = 0_usize;
        let mut total_edges = 0_usize;
        let mut allowed = vec![Vec::new(); n];
        let mut residuals = Vec::new();
        for (i, row) in reference.rows.iter().enumerate() {
            if row.is_empty() || row.len() > MAX_ACTIONS_PER_STATE { return Err(Error::Extent("rate actions")); }
            let mut action_ids = BTreeSet::new();
            for action in row {
                let a = &action.linear;
                total_actions = total_actions.checked_add(1).ok_or(Error::Arithmetic("rate actions"))?;
                total_edges = total_edges.checked_add(a.edges.len()).ok_or(Error::Arithmetic("rate edges"))?;
                if total_actions > MAX_TOTAL_ACTIONS || total_edges > MAX_TOTAL_EDGES { return Err(Error::Extent("rate input")); }
                if !action_ids.insert(a.id) { return Err(Error::Duplicate("rate action")); }
                if action.holding_time <= 0 { return Err(Error::Invalid("strict positive holding time")); }
                if action.additive_costs.len() != reference.axes.len() || action.additive_costs.iter().any(|v| *v < 0) {
                    return Err(Error::Invalid("additive cost domain"));
                }
                let mut mass = 0_i128;
                for e in &a.edges {
                    if e.state >= n || e.weight < 0 || e.weight > ONE { return Err(Error::Invalid("rate edge")); }
                    mass = add128(mass, i128::from(e.weight), &mut work)?;
                }
                if mass != SCALE { return Err(Error::Invalid("exact row-stochastic Q32 mass")); }
                tick(&mut work.action_rows)?;
                let ph = dot_exact(&a.edges, &proposal.reward_potential, &mut work)?;
                let r = mul128(i128::from(a.reward), SCALE, &mut work)?;
                let rt = mul128(i128::from(reference.reward_rate_floor), i128::from(action.holding_time), &mut work)?;
                let h = mul128(i128::from(proposal.reward_potential[i]), SCALE, &mut work)?;
                let first = sub128(r, rt, &mut work)?;
                let second = add128(first, ph, &mut work)?;
                let reward = sub128(second, h, &mut work)?;
                let mut cost_slacks = Vec::new();
                for (j, axis) in reference.axes.iter().enumerate() {
                    let pk = dot_exact(&a.edges, &proposal.cost_potentials[j], &mut work)?;
                    let bt = mul128(i128::from(axis.rate_ceiling), i128::from(action.holding_time), &mut work)?;
                    let c = mul128(i128::from(action.additive_costs[j]), SCALE, &mut work)?;
                    let k = mul128(i128::from(proposal.cost_potentials[j][i]), SCALE, &mut work)?;
                    let first = sub128(bt, c, &mut work)?;
                    let second = sub128(first, pk, &mut work)?;
                    cost_slacks.push(add128(second, k, &mut work)?);
                }
                let hard = guard_slacks(&reference.hard_guards, &a.hard_values, &mut work)?;
                let good = reward >= 0 && cost_slacks.iter().all(|v| *v >= 0) && hard.iter().all(|v| *v >= 0);
                if good { allowed[i].push(a.id); }
                residuals.push(RateResidual { state: i, action: a.id, reward_slack: reward,
                    cost_slacks, guard_slacks_raw: hard, allowed: good });
            }
        }
        let connectivity = if let Some(policy) = &proposal.selected_actions {
            Some(selected_connectivity(&reference.rows, policy, &mut work)?)
        } else { None };
        let selected_pass = if let (Some(policy), Some(c)) = (&proposal.selected_actions, &connectivity) {
            Some(c.strongly_connected && policy.iter().enumerate().all(|(i, id)| allowed[i].contains(id)))
        } else { None };
        Ok(RateReport { binding: reference.binding.clone(), model_scope: scope,
            reward_rate_floor: reference.reward_rate_floor, axes: reference.axes.clone(),
            reward_potential: proposal.reward_potential.clone(), cost_potentials: proposal.cost_potentials.clone(),
            residuals, all_states_nonempty: allowed.iter().all(|v| !v.is_empty()), allowed_actions: allowed,
            selected_actions: proposal.selected_actions.clone(), connectivity, selected_policy_certified: selected_pass })
    })();
    complete(work, result)
}
