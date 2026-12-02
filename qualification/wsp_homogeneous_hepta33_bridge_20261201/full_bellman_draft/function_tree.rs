//! Source-only complete six-tick function tree for the stored 33-mass law.
//! No private input loader, CLI, machine float, H/head, optimizer or authority.
//!
//! Profile: exact homogeneous mass maps, and literal RN64 full-prefix fees.
//! Every node invocation has a separate activation. Only immutable coefficients
//! and T^T m within ONE invocation are shared; no alpha Cartesian products.
use crate::law_adapter::Chart33;
use crate::law_adapter::Controller;
use crate::law_adapter::LawCapsule33;
use crate::law_adapter::Outcome;
use crate::law_adapter::SourcePins;
use crate::literal64 as rn;
use crate::source_interface as interface;
use crate::wide_dyadic::Dyadic;
use crate::wide_dyadic::Limits;
use crate::wide_dyadic::Refusal;
use crate::wide_dyadic::Work;
use core::cmp::Ordering;

pub const PROFILE: &str = "hepta33-six-tick-exact-maps-literal-fees-function-tree-draft-v1";
pub const NODE_CAP: usize = 1317;
pub const EDGE_CAP: usize = 1316;
pub const CONTINUATION_CAP: usize = 1110;
const WIDTH: usize = 33;
const SIGN: u64 = 1 << 63;

#[derive(Clone, Debug)]
pub enum Error {
    Exact(Refusal),
    RN(rn::Error),
    Interface(interface::Error),
    Structural(&'static str),
    CounterOverflow,
}
impl From<Refusal> for Error {
    fn from(e: Refusal) -> Self {
        Self::Exact(e)
    }
}
impl From<rn::Error> for Error {
    fn from(e: rn::Error) -> Self {
        Self::RN(e)
    }
}
impl From<interface::Error> for Error {
    fn from(e: interface::Error) -> Self {
        Self::Interface(e)
    }
}
type Result<T> = core::result::Result<T, Error>;

#[derive(Clone, Debug, Default)]
pub struct Counts {
    pub compile_calls_attempted: u64,
    pub compile_calls_completed: u64,
    pub nodes_attempted: u64,
    pub nodes_returned: u64,
    pub continuations_attempted: u64,
    pub continuations_returned: u64,
    pub edges_attempted: u64,
    pub edges_returned: u64,
    pub evaluation_calls_attempted: u64,
    pub evaluation_calls_completed: u64,
    pub activations_attempted: u64,
    pub activations_returned: u64,
    pub branch_evaluations_attempted: u64,
    pub branch_evaluations_returned: u64,
}
fn increment(value: &mut u64, maximum: usize, message: &'static str) -> Result<()> {
    *value = value.checked_add(1).ok_or(Error::CounterOverflow)?;
    if *value > maximum as u64 {
        return Err(Error::Structural(message));
    }
    Ok(())
}
#[derive(Clone, Debug)]
pub struct Budget {
    pub exact: Work,
    pub literal_fee: rn::Work,
    pub counts: Counts,
}
impl Budget {
    /// Operation and limb caps are refusal bounds, not CPU-completion promises.
    /// In particular, no all-domain completion claim follows from the limb cap.
    pub fn new() -> Result<Self> {
        Ok(Self {
            exact: Work::new(Limits {
                magnitude_bits: 32768,
                absolute_exponent: 32768,
                operation_attempts: 3_000_000,
                limb_iterations: 1_000_000_000,
            })?,
            literal_fee: rn::Work::new(6000, 8_000_000)?,
            counts: Counts::default(),
        })
    }
}

#[derive(Clone, Debug, Default)]
pub struct LawPrefix {
    pub phase: &'static str,
    pub tick: usize,
    pub row: usize,
    pub column: usize,
    pub zero: Option<Dyadic>,
    pub one: Option<Dyadic>,
    pub two: Option<Dyadic>,
    pub failure: Option<Dyadic>,
    pub success: Option<Dyadic>,
    pub confusion: Vec<Dyadic>,
    pub reliability: Vec<Dyadic>,
    pub complement: Vec<Dyadic>,
    pub tables: Vec<Vec<Dyadic>>,
    /// Per tick: negative0,positive0,negative1,positive1.
    pub emission_pairs: Vec<Vec<Dyadic>>,
    /// Per tick, output symbol, destination coordinate.
    pub success_factors: Vec<Vec<Vec<Dyadic>>>,
    /// g[t] = T[t] ... T[5] indicator(coordinate>0), t=0..6.
    pub forecast: Vec<Vec<Dyadic>>,
    pub current_product: Option<Dyadic>,
    pub current_sum: Option<Dyadic>,
    pub complete: bool,
}
#[derive(Clone, Debug)]
struct ExactBook {
    zero: Dyadic,
    two: Dyadic,
    failure: Dyadic,
    tables: Vec<Vec<Dyadic>>,
    success_factors: Vec<Vec<Vec<Dyadic>>>,
    forecast: Vec<Vec<Dyadic>>,
}
fn exact_word(word: u64, budget: &mut Budget) -> Result<Dyadic> {
    Ok(Dyadic::from_f64_word(word, &mut budget.exact)?)
}
fn positive_coordinate(word: u64) -> bool {
    word & SIGN == 0 && word & !SIGN != 0
}
fn materialize(law: &LawCapsule33, p: &mut LawPrefix, budget: &mut Budget) -> Result<ExactBook> {
    if !p.phase.is_empty() {
        return Err(Error::Structural("FRESH_LAW_PREFIX"));
    }
    p.phase = "constants";
    let zero = Dyadic::from_scaled_i64(0, 0, &mut budget.exact)?;
    p.zero = Some(zero.clone());
    let one = Dyadic::from_scaled_i64(1, 0, &mut budget.exact)?;
    p.one = Some(one.clone());
    let two = Dyadic::from_scaled_i64(2, 0, &mut budget.exact)?;
    p.two = Some(two.clone());
    let failure = exact_word(law.failure_word(), budget)?;
    p.failure = Some(failure.clone());
    let success = one.subtract(&failure, &mut budget.exact)?;
    p.success = Some(success.clone());
    for &word in law.confusion() {
        p.confusion.push(exact_word(word, budget)?);
    }

    p.phase = "six_tables";
    for tick in 0..6 {
        p.tick = tick;
        p.tables.push(Vec::with_capacity(WIDTH * WIDTH));
        for (index, &word) in law.slots()[tick]
            .transition_row_major_words
            .iter()
            .enumerate()
        {
            p.row = index / WIDTH;
            p.column = index % WIDTH;
            p.tables[tick].push(exact_word(word, budget)?);
        }
    }
    p.phase = "six_exact_emissions";
    for tick in 0..6 {
        p.tick = tick;
        let r = exact_word(law.slots()[tick].reliability_word, budget)?;
        p.reliability.push(r.clone());
        let complement = one.subtract(&r, &mut budget.exact)?;
        p.complement.push(complement.clone());
        p.emission_pairs.push(Vec::with_capacity(4));
        p.success_factors
            .push(vec![Vec::with_capacity(WIDTH), Vec::with_capacity(WIDTH)]);
        for y in 0..2 {
            p.row = y;
            let first = r.multiply(&p.confusion[y], &mut budget.exact)?;
            p.current_sum = Some(first.clone());
            let second = complement.multiply(&p.confusion[2 + y], &mut budget.exact)?;
            p.current_product = Some(second.clone());
            let negative = first.add(&second, &mut budget.exact)?;
            p.emission_pairs[tick].push(negative.clone());
            let first = complement.multiply(&p.confusion[y], &mut budget.exact)?;
            p.current_sum = Some(first.clone());
            let second = r.multiply(&p.confusion[2 + y], &mut budget.exact)?;
            p.current_product = Some(second.clone());
            let positive = first.add(&second, &mut budget.exact)?;
            p.emission_pairs[tick].push(positive.clone());
            for destination in 0..WIDTH {
                p.column = destination;
                let e = if positive_coordinate(law.coordinates()[destination]) {
                    &positive
                } else {
                    &negative
                };
                p.success_factors[tick][y].push(success.multiply(e, &mut budget.exact)?);
            }
        }
    }
    p.phase = "shared_terminal_forecast_coefficients";
    p.forecast = vec![Vec::new(); 7];
    p.forecast[6] = law
        .coordinates()
        .iter()
        .map(|&word| {
            if positive_coordinate(word) {
                one.clone()
            } else {
                zero.clone()
            }
        })
        .collect();
    for tick in (0..6).rev() {
        p.tick = tick;
        for source in 0..WIDTH {
            p.row = source;
            let mut sum = zero.clone();
            p.current_sum = Some(sum.clone());
            for destination in 0..WIDTH {
                p.column = destination;
                let product = p.tables[tick][source * WIDTH + destination]
                    .multiply(&p.forecast[tick + 1][destination], &mut budget.exact)?;
                p.current_product = Some(product.clone());
                sum = sum.add(&product, &mut budget.exact)?;
                p.current_sum = Some(sum.clone());
            }
            p.forecast[tick].push(sum);
        }
    }
    let result = ExactBook {
        zero,
        two,
        failure,
        tables: p.tables.clone(),
        success_factors: p.success_factors.clone(),
        forecast: p.forecast.clone(),
    };
    p.phase = "law_complete";
    p.complete = true;
    Ok(result)
}

#[derive(Clone, Debug)]
pub struct EdgeRecord {
    pub outcome: Outcome,
    pub child_attempted_index: usize,
    pub child: Option<usize>,
}
#[derive(Clone, Debug)]
pub struct ContinuationRecord {
    pub action: u8,
    pub source_recipe: crate::law_adapter::ChargeRecipe,
    pub literal_fee_trace: Option<[u64; 5]>,
    pub literal_edge_fee_word: Option<u64>,
    pub exact_edge_fee: Option<Dyadic>,
    pub branches: Vec<EdgeRecord>,
    pub complete: bool,
}
#[derive(Clone, Debug)]
pub struct NodeRecord {
    pub index: usize,
    pub controller: Controller,
    pub legal: [bool; 6],
    pub continuations: Vec<ContinuationRecord>,
    pub complete: bool,
}
#[derive(Clone, Debug, Default)]
pub struct CompilePrefix {
    pub phase: &'static str,
    pub current_node: usize,
    pub current_action: u8,
    pub current_branch: usize,
    pub law: LawPrefix,
    pub current_literal_fee: interface::Prefix,
    pub nodes: Vec<NodeRecord>,
    pub error: Option<Error>,
    pub complete: bool,
}
#[derive(Clone, Debug)]
pub struct Program {
    sources: SourcePins,
    exact: ExactBook,
    nodes: Vec<NodeRecord>,
}
impl Program {
    pub fn sources(&self) -> &SourcePins {
        &self.sources
    }
    pub fn nodes(&self) -> &[NodeRecord] {
        &self.nodes
    }
    pub fn profile(&self) -> &'static str {
        PROFILE
    }
    pub fn original_f64_filter_equivalence(&self) -> bool {
        false
    }
    pub fn original_source_identity_authenticated(&self) -> bool {
        false
    }
    pub fn quality_or_production_authority(&self) -> bool {
        false
    }
}
fn compile_node(
    law: &LawCapsule33,
    prefix: &mut CompilePrefix,
    budget: &mut Budget,
) -> Result<usize> {
    let c = law.controller();
    if c.tick > 6 || c.terminal || c.submitted.is_some() {
        return Err(Error::Structural("DERIVED_NONTERMINAL_CONTROLLER"));
    }
    let index = prefix.nodes.len();
    prefix.phase = "node_started";
    prefix.current_node = index;
    increment(&mut budget.counts.nodes_attempted, NODE_CAP, "NODE_CAP")?;
    let legal = law.legal();
    if !legal[0] || !legal[4] || !legal[5] || (legal[2] && legal[3]) {
        return Err(Error::Structural("ORIGINAL_LEGAL_ACTIONS"));
    }
    prefix.nodes.push(NodeRecord {
        index,
        controller: c.clone(),
        legal,
        continuations: Vec::new(),
        complete: false,
    });
    for action in 1..=3_u8 {
        if !legal[action as usize] {
            continue;
        }
        prefix.phase = "continuation_started";
        prefix.current_node = index;
        prefix.current_action = action;
        increment(
            &mut budget.counts.continuations_attempted,
            CONTINUATION_CAP,
            "CONTINUATION_CAP",
        )?;
        let plans = law.continuation_plan(action).map_err(Error::Structural)?;
        let recipe = plans
            .first()
            .ok_or(Error::Structural("EMPTY_CONTINUATION"))?
            .cost
            .clone();
        let action_index = prefix.nodes[index].continuations.len();
        prefix.nodes[index].continuations.push(ContinuationRecord {
            action,
            source_recipe: recipe,
            literal_fee_trace: None,
            literal_edge_fee_word: None,
            exact_edge_fee: None,
            branches: Vec::new(),
            complete: false,
        });
        prefix.current_literal_fee = interface::Prefix::default();
        let fee = interface::literal_fee(
            law,
            action,
            &mut budget.literal_fee,
            &mut prefix.current_literal_fee,
        )?;
        prefix.nodes[index].continuations[action_index].literal_fee_trace = Some(fee.trace_words());
        prefix.nodes[index].continuations[action_index].literal_edge_fee_word =
            Some(fee.edge_fee_word());
        if rn::numeric_key(fee.edge_fee_word())? < SIGN {
            return Err(Error::Structural("NONNEGATIVE_LITERAL_FEE"));
        }
        let exact_fee = exact_word(fee.edge_fee_word(), budget)?;
        prefix.nodes[index].continuations[action_index].exact_edge_fee = Some(exact_fee);
        for (branch_index, plan) in plans.into_iter().enumerate() {
            prefix.phase = "edge_started";
            prefix.current_node = index;
            prefix.current_action = action;
            prefix.current_branch = branch_index;
            increment(&mut budget.counts.edges_attempted, EDGE_CAP, "EDGE_CAP")?;
            let child_attempted_index = prefix.nodes.len();
            prefix.nodes[index].continuations[action_index]
                .branches
                .push(EdgeRecord {
                    outcome: plan.outcome,
                    child_attempted_index,
                    child: None,
                });
            let next = law
                .literal_successor(action, plan.outcome, &fee)
                .map_err(Error::Structural)?;
            if next.controller().tick != c.tick + 1 {
                return Err(Error::Structural("STRICT_FORWARD_TICK"));
            }
            let child = compile_node(&next, prefix, budget)?;
            prefix.phase = "edge_returned";
            prefix.current_node = index;
            prefix.current_action = action;
            prefix.current_branch = branch_index;
            prefix.nodes[index].continuations[action_index].branches[branch_index].child =
                Some(child);
            increment(
                &mut budget.counts.edges_returned,
                EDGE_CAP,
                "EDGE_RETURN_CAP",
            )?;
        }
        prefix.nodes[index].continuations[action_index].complete = true;
        increment(
            &mut budget.counts.continuations_returned,
            CONTINUATION_CAP,
            "CONTINUATION_RETURN_CAP",
        )?;
    }
    prefix.nodes[index].complete = true;
    increment(
        &mut budget.counts.nodes_returned,
        NODE_CAP,
        "NODE_RETURN_CAP",
    )?;
    Ok(index)
}

/// Complete fixed initial-controller tree only. No arbitrary supplied topology.
pub fn compile(
    law: &LawCapsule33,
    prefix: &mut CompilePrefix,
    budget: &mut Budget,
) -> Result<Program> {
    if !prefix.phase.is_empty()
        || !prefix.nodes.is_empty()
        || prefix.complete
        || prefix.error.is_some()
    {
        return Err(Error::Structural("FRESH_COMPILE_PREFIX"));
    }
    let result = (|| {
        increment(
            &mut budget.counts.compile_calls_attempted,
            1,
            "ONE_COMPILE_CALL",
        )?;
        prefix.phase = "root_admission";
        law.require_initial_controller()
            .map_err(Error::Structural)?;
        interface::require_original_grid(law)?;
        let book = materialize(law, &mut prefix.law, budget)?;
        let root = compile_node(law, prefix, budget)?;
        if root != 0
            || prefix.nodes.is_empty()
            || prefix.nodes.len() > NODE_CAP
            || prefix
                .nodes
                .iter()
                .filter(|n| n.controller.tick < 6)
                .count()
                > 555
            || prefix
                .nodes
                .iter()
                .filter(|n| n.controller.tick == 6)
                .count()
                > 762
            || budget.counts.nodes_attempted != budget.counts.nodes_returned
            || budget.counts.continuations_attempted != budget.counts.continuations_returned
            || budget.counts.edges_attempted != budget.counts.edges_returned
            || budget.counts.edges_returned + 1 != budget.counts.nodes_returned
            || prefix.nodes.iter().any(|node| {
                !node.complete
                    || node.continuations.iter().any(|a| {
                        !a.complete
                            || a.exact_edge_fee.is_none()
                            || a.branches.iter().any(|edge| edge.child.is_none())
                    })
            })
        {
            return Err(Error::Structural("COMPLETE_FUNCTION_TREE"));
        }
        let program = Program {
            sources: law.sources().clone(),
            exact: book,
            nodes: prefix.nodes.clone(),
        };
        increment(
            &mut budget.counts.compile_calls_completed,
            1,
            "ONE_COMPILE_COMPLETION",
        )?;
        prefix.phase = "compile_complete";
        prefix.complete = true;
        Ok(program)
    })();
    if let Err(error) = &result {
        prefix.error = Some(error.clone());
        prefix.phase = "compile_refused";
    }
    result
}

#[derive(Clone, Debug)]
pub struct BranchEvaluation {
    pub action: u8,
    pub ordinal: usize,
    pub outcome: Outcome,
    pub child_node: usize,
    pub child_activation_attempted_index: Option<usize>,
    pub child_activation: Option<usize>,
    pub child_chart: Option<std::sync::Arc<Vec<Dyadic>>>,
    pub child_value: Option<Dyadic>,
    pub fee_times_child_b: Option<Dyadic>,
    pub charged_value: Option<Dyadic>,
    pub cumulative_action_value: Option<Dyadic>,
    pub complete: bool,
}
#[derive(Clone, Debug)]
pub struct Activation {
    pub node: usize,
    pub chart: std::sync::Arc<Vec<Dyadic>>,
    pub phase: &'static str,
    pub row: usize,
    pub column: usize,
    pub advanced_mass: Vec<Dyadic>,
    pub terminal_positive_mass: Option<Dyadic>,
    pub terminal_twice_positive: Option<Dyadic>,
    pub action_values: [Option<Dyadic>; 6],
    pub current_product: Option<Dyadic>,
    pub current_sum: Option<Dyadic>,
    pub branches: Vec<BranchEvaluation>,
    pub selected_action: Option<u8>,
    pub value: Option<Dyadic>,
    pub complete: bool,
}
#[derive(Clone, Debug, Default)]
pub struct EvaluationPrefix {
    pub phase: &'static str,
    pub current_node: usize,
    pub current_action: u8,
    pub current_branch: usize,
    pub root_words_decoded: Vec<Dyadic>,
    pub pending_child_chart: Vec<Dyadic>,
    pub pending_child_b: Option<Dyadic>,
    pub activations: Vec<Activation>,
    pub error: Option<Error>,
    pub complete: bool,
}
#[derive(Clone, Debug)]
pub struct Evaluation {
    initial_action_values: [Option<Dyadic>; 6],
    initial_action: u8,
    initial_value: Dyadic,
    source_pins: SourcePins,
}
impl Evaluation {
    pub fn initial_action_values(&self) -> &[Option<Dyadic>; 6] {
        &self.initial_action_values
    }
    pub fn initial_action(&self) -> u8 {
        self.initial_action
    }
    pub fn initial_value(&self) -> &Dyadic {
        &self.initial_value
    }
    pub fn source_pins(&self) -> &SourcePins {
        &self.source_pins
    }
    pub fn original_f64_value_identity(&self) -> bool {
        false
    }
    pub fn authenticated_original_mass(&self) -> bool {
        false
    }
    pub fn quality_or_production_authority(&self) -> bool {
        false
    }
}
fn evaluate_node(
    program: &Program,
    node_index: usize,
    chart: std::sync::Arc<Vec<Dyadic>>,
    prefix: &mut EvaluationPrefix,
    budget: &mut Budget,
) -> Result<(u8, Dyadic)> {
    prefix.phase = "activation_started";
    prefix.current_node = node_index;
    increment(
        &mut budget.counts.activations_attempted,
        NODE_CAP,
        "ACTIVATION_CAP",
    )?;
    if node_index != prefix.activations.len() || chart.len() != WIDTH + 1 {
        return Err(Error::Structural("UNMERGED_TREE_AND_COMPLETE_CHART"));
    }
    let node = program
        .nodes
        .get(node_index)
        .ok_or(Error::Structural("COMPILED_NODE"))?;
    let tick = node.controller.tick as usize;
    let book = &program.exact;
    prefix.activations.push(Activation {
        node: node_index,
        chart: chart.clone(),
        phase: "terminal_values",
        row: 0,
        column: 0,
        advanced_mass: Vec::new(),
        terminal_positive_mass: None,
        terminal_twice_positive: None,
        action_values: std::array::from_fn(|_| None),
        current_product: None,
        current_sum: None,
        branches: Vec::new(),
        selected_action: None,
        value: None,
        complete: false,
    });
    prefix.activations[node_index].action_values[0] = Some(book.zero.clone());
    let mut positive = book.zero.clone();
    prefix.activations[node_index].current_sum = Some(positive.clone());
    for coordinate in 0..WIDTH {
        prefix.activations[node_index].column = coordinate;
        let product =
            book.forecast[tick][coordinate].multiply(&chart[coordinate], &mut budget.exact)?;
        prefix.activations[node_index].current_product = Some(product.clone());
        positive = positive.add(&product, &mut budget.exact)?;
        prefix.activations[node_index].current_sum = Some(positive.clone());
    }
    prefix.activations[node_index].terminal_positive_mass = Some(positive.clone());
    let twice = book.two.multiply(&positive, &mut budget.exact)?;
    prefix.activations[node_index].terminal_twice_positive = Some(twice.clone());
    let submit0 = chart[WIDTH].subtract(&twice, &mut budget.exact)?;
    prefix.activations[node_index].action_values[4] = Some(submit0);
    let submit1 = twice.subtract(&chart[WIDTH], &mut budget.exact)?;
    prefix.activations[node_index].action_values[5] = Some(submit1);

    if !node.continuations.is_empty() {
        prefix.activations[node_index].phase = "one_shared_T_transpose_mass";
        for destination in 0..WIDTH {
            prefix.activations[node_index].row = destination;
            let mut sum = book.zero.clone();
            prefix.activations[node_index].current_sum = Some(sum.clone());
            for source in 0..WIDTH {
                prefix.activations[node_index].column = source;
                let product = book.tables[tick][source * WIDTH + destination]
                    .multiply(&chart[source], &mut budget.exact)?;
                prefix.activations[node_index].current_product = Some(product.clone());
                sum = sum.add(&product, &mut budget.exact)?;
                prefix.activations[node_index].current_sum = Some(sum.clone());
            }
            prefix.activations[node_index].advanced_mass.push(sum);
        }
    }
    for action in &node.continuations {
        prefix.current_node = node_index;
        prefix.current_action = action.action;
        prefix.activations[node_index].phase = "continuation_value";
        let fee = action
            .exact_edge_fee
            .as_ref()
            .ok_or(Error::Structural("COMPILED_EXACT_FEE"))?;
        let mut value = book.zero.clone();
        prefix.activations[node_index].action_values[action.action as usize] = Some(value.clone());
        for (ordinal, edge) in action.branches.iter().enumerate() {
            prefix.current_node = node_index;
            prefix.current_action = action.action;
            prefix.current_branch = ordinal;
            increment(
                &mut budget.counts.branch_evaluations_attempted,
                EDGE_CAP,
                "BRANCH_EVALUATION_CAP",
            )?;
            let child_node = edge.child.ok_or(Error::Structural("COMPILED_CHILD"))?;
            let branch_index = prefix.activations[node_index].branches.len();
            prefix.activations[node_index]
                .branches
                .push(BranchEvaluation {
                    action: action.action,
                    ordinal,
                    outcome: edge.outcome,
                    child_node,
                    child_activation_attempted_index: None,
                    child_activation: None,
                    child_chart: None,
                    child_value: None,
                    fee_times_child_b: None,
                    charged_value: None,
                    cumulative_action_value: None,
                    complete: false,
                });
            prefix.pending_child_chart.clear();
            prefix.pending_child_b = None;
            let mut child_b = match edge.outcome {
                Outcome::NoDue => chart[WIDTH].clone(),
                Outcome::Failure => book.failure.multiply(&chart[WIDTH], &mut budget.exact)?,
                Outcome::Success(_) => book.zero.clone(),
            };
            prefix.pending_child_b = Some(child_b.clone());
            for destination in 0..WIDTH {
                let advanced = &prefix.activations[node_index].advanced_mass[destination];
                let mapped = match edge.outcome {
                    Outcome::NoDue => advanced.clone(),
                    Outcome::Failure => book.failure.multiply(advanced, &mut budget.exact)?,
                    Outcome::Success(y) => {
                        let factors = book.success_factors[tick]
                            .get(y as usize)
                            .ok_or(Error::Structural("DERIVED_BINARY_SYMBOL"))?;
                        factors[destination].multiply(advanced, &mut budget.exact)?
                    }
                };
                prefix.pending_child_chart.push(mapped.clone());
                if matches!(edge.outcome, Outcome::Success(_)) {
                    child_b = child_b.add(&mapped, &mut budget.exact)?;
                    prefix.pending_child_b = Some(child_b.clone());
                }
            }
            prefix.pending_child_chart.push(child_b.clone());
            let child_chart = std::sync::Arc::new(std::mem::take(&mut prefix.pending_child_chart));
            prefix.activations[node_index].branches[branch_index].child_chart =
                Some(child_chart.clone());
            let child_activation = prefix.activations.len();
            prefix.activations[node_index].branches[branch_index]
                .child_activation_attempted_index = Some(child_activation);
            // No result memoization: even an identical controller/function with
            // a different chart gets its own derived node and activation.
            let (_, child_value) = evaluate_node(program, child_node, child_chart, prefix, budget)?;
            prefix.phase = "branch_value_after_child";
            prefix.current_node = node_index;
            prefix.current_action = action.action;
            prefix.current_branch = ordinal;
            prefix.activations[node_index].phase = "branch_fee_after_child";
            prefix.activations[node_index].branches[branch_index].child_activation =
                Some(child_activation);
            prefix.activations[node_index].branches[branch_index].child_value =
                Some(child_value.clone());
            // The fee is multiplied by the CHILD b, including failure/no-due
            // branches. It is not charged once at an assumed normalized parent.
            let fee_times_b = fee.multiply(&child_b, &mut budget.exact)?;
            prefix.activations[node_index].branches[branch_index].fee_times_child_b =
                Some(fee_times_b.clone());
            let charged = child_value.subtract(&fee_times_b, &mut budget.exact)?;
            prefix.activations[node_index].branches[branch_index].charged_value =
                Some(charged.clone());
            value = value.add(&charged, &mut budget.exact)?;
            prefix.activations[node_index].branches[branch_index].cumulative_action_value =
                Some(value.clone());
            prefix.activations[node_index].action_values[action.action as usize] =
                Some(value.clone());
            prefix.activations[node_index].branches[branch_index].complete = true;
            increment(
                &mut budget.counts.branch_evaluations_returned,
                EDGE_CAP,
                "BRANCH_RETURN_CAP",
            )?;
        }
    }
    prefix.current_node = node_index;
    prefix.activations[node_index].phase = "lowest_id_max";
    let mut selected = 0_u8;
    let mut best = prefix.activations[node_index].action_values[0]
        .clone()
        .ok_or(Error::Structural("LEGAL_STOP_VALUE"))?;
    prefix.activations[node_index].selected_action = Some(selected);
    prefix.activations[node_index].value = Some(best.clone());
    for action in 1..=5_u8 {
        prefix.current_action = action;
        if !node.legal[action as usize] {
            if prefix.activations[node_index].action_values[action as usize].is_some() {
                return Err(Error::Structural("NO_ILLEGAL_Q_VALUE"));
            }
            continue;
        }
        let candidate = prefix.activations[node_index].action_values[action as usize]
            .as_ref()
            .ok_or(Error::Structural("ALL_LEGAL_Q_VALUES"))?;
        if candidate.compare(&best, &mut budget.exact)? == Ordering::Greater {
            selected = action;
            best = candidate.clone();
        }
        // Equal values retain the already selected lower action ID.
        prefix.activations[node_index].selected_action = Some(selected);
        prefix.activations[node_index].value = Some(best.clone());
    }
    prefix.activations[node_index].selected_action = Some(selected);
    prefix.activations[node_index].value = Some(best.clone());
    increment(
        &mut budget.counts.activations_returned,
        NODE_CAP,
        "ACTIVATION_RETURN_CAP",
    )?;
    prefix.activations[node_index].phase = "activation_complete";
    prefix.activations[node_index].complete = true;
    Ok((selected, best))
}

/// One root query. Chart admits nonnegative finite m and strictly positive b;
/// no sum(m)=b constraint is introduced. Child zero charts are not divided or
/// pruned. Caller must retain Prefix and Budget on every Result, including Err.
pub fn evaluate(
    program: &Program,
    chart: &Chart33,
    prefix: &mut EvaluationPrefix,
    budget: &mut Budget,
) -> Result<Evaluation> {
    if !prefix.phase.is_empty()
        || !prefix.activations.is_empty()
        || prefix.complete
        || prefix.error.is_some()
    {
        return Err(Error::Structural("FRESH_EVALUATION_PREFIX"));
    }
    let result = (|| {
        increment(
            &mut budget.counts.evaluation_calls_attempted,
            1,
            "ONE_ROOT_QUERY",
        )?;
        prefix.phase = "root_chart_decode";
        let (mass, b) = chart.words();
        for word in mass.iter().copied().chain(core::iter::once(b)) {
            prefix.root_words_decoded.push(exact_word(word, budget)?);
        }
        let input = std::sync::Arc::new(prefix.root_words_decoded.clone());
        let (action, value) = evaluate_node(program, 0, input, prefix, budget)?;
        if prefix.activations.len() != program.nodes.len()
            || budget.counts.activations_attempted != budget.counts.activations_returned
            || budget.counts.branch_evaluations_attempted
                != budget.counts.branch_evaluations_returned
            || budget.counts.branch_evaluations_returned + 1 != budget.counts.activations_returned
            || prefix
                .activations
                .iter()
                .any(|a| !a.complete || a.branches.iter().any(|b| !b.complete))
        {
            return Err(Error::Structural("COMPLETE_ALL_ACTION_FUNCTION_TREE"));
        }
        let result = Evaluation {
            initial_action_values: prefix.activations[0].action_values.clone(),
            initial_action: action,
            initial_value: value,
            source_pins: program.sources.clone(),
        };
        increment(
            &mut budget.counts.evaluation_calls_completed,
            1,
            "ONE_ROOT_QUERY_COMPLETION",
        )?;
        prefix.phase = "evaluation_complete";
        prefix.complete = true;
        Ok(result)
    })();
    if let Err(error) = &result {
        prefix.error = Some(error.clone());
        prefix.phase = "evaluation_refused";
    }
    result
}

// Pure framed retention; the mathematical implementation above is unchanged.
#[path = "retention.rs"]
pub mod retention;
