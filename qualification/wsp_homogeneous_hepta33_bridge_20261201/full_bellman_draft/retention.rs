//! DRAFT exact, framed retention of full-function-tree returns and failures.
//! No scientific operation, original input admission, file opening or authority.
//! The caller owns the writer, retained Prefix/Budget, fsync and whole-byte hash.
use super::*;
use std::collections::BTreeMap;
use std::io::Read;
use std::io::Write;
use std::io::{self};
use std::sync::Arc;

pub const WIRE_MAGIC: &[u8; 8] = b"H33RET1\n";
pub const WIRE_CAP: u64 = 512 << 20;
pub const FRAME_CAP: usize = 8 << 20;
pub const METADATA_CAP: u64 = 64 << 20;
pub const DYADIC_CAP: u64 = 100_000;
pub const CHART_CAP: usize = NODE_CAP + 1;
pub const FRAME_COUNT_CAP: u64 = 8192;
pub const ATOM_CAP: u64 = 4_000_000;
const TEXT_CAP: usize = 256;
const BYTE_STRING_CAP: usize = 54_000;
const DEPTH_CAP: usize = 16;
const END: u16 = u16::MAX;

#[derive(Clone, Debug)]
pub enum CodecError {
    Shape(&'static str),
    CounterOverflow,
    FrameCap,
    WireCap,
    MetadataCap,
    ScalarCap,
    AtomCap,
    DepthCap,
    Reentry,
    Truncated,
    TrailingBytes,
    Io { kind: io::ErrorKind },
}
type CResult<T> = core::result::Result<T, CodecError>;
fn add(x: &mut u64, n: u64) -> CResult<()> {
    *x = x.checked_add(n).ok_or(CodecError::CounterOverflow)?;
    Ok(())
}
fn limited(x: usize, cap: usize, name: &'static str) -> CResult<()> {
    if x > cap {
        Err(CodecError::Shape(name))
    } else {
        Ok(())
    }
}
fn usize_word(x: usize) -> CResult<u64> {
    u64::try_from(x).map_err(|_| CodecError::CounterOverflow)
}

/// Encoding work is separate from all mathematical Work. Requested write bytes
/// may include a remaining suffix requested again after a short successful write.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct CodecWork {
    pub frames_attempted: u64,
    pub frames_built: u64,
    pub frames_returned: u64,
    pub atoms_attempted: u64,
    pub atoms_encoded: u64,
    pub dyadics_attempted: u64,
    pub dyadics_returned: u64,
    pub limbs_encoded: u64,
    pub metadata_bytes_built: u64,
    pub payload_bytes_built: u64,
    pub io_calls_attempted: u64,
    pub io_calls_returned: u64,
    pub io_bytes_requested: u64,
    pub wire_bytes_confirmed: u64,
    pub flush_attempted: u64,
    pub flush_returned: u64,
}
#[derive(Clone, Debug, Default)]
pub struct WritePrefix {
    pub started: bool,
    pub complete: bool,
    pub rejected_reentry: bool,
    pub phase: &'static str,
    pub frame_kind: u16,
    pub frame_index: u32,
    pub current_header: Vec<u8>,
    pub current_payload: Vec<u8>,
    pub magic_confirmed: usize,
    pub current_header_confirmed: usize,
    pub current_payload_confirmed: usize,
    pub error: Option<CodecError>,
    pub work: CodecWork,
}
/// Exact original byte/word inputs are retained separately from canonical real
/// dyadics (which intentionally identify the two IEEE zero signs). These bytes
/// are opaque evidence: this codec does not authenticate or decode the capsule.
pub struct Snapshot<'a> {
    pub original_capsule: Option<&'a [u8]>,
    pub original_root_chart: Option<&'a Chart33>,
    pub compile_prefix: &'a CompilePrefix,
    pub program: Option<&'a Program>,
    pub evaluation_prefix: Option<&'a EvaluationPrefix>,
    pub evaluation: Option<&'a Evaluation>,
    pub budget: &'a Budget,
}

/// A frame-local borrowed value tree. It borrows limb arrays and scientific
/// values; it does not recompute, normalize, compare or round any of them.
enum V<'a> {
    Null,
    Bool(bool),
    U(u64),
    I(i64),
    Bytes(&'a [u8]),
    Text(&'a str),
    D(&'a Dyadic),
    List(Vec<V<'a>>),
    Map(Vec<(&'static str, V<'a>)>),
}
fn u(x: usize) -> CResult<V<'static>> {
    Ok(V::U(usize_word(x)?))
}
fn opt_u(x: Option<u64>) -> V<'static> {
    x.map_or(V::Null, V::U)
}
fn opt_usize(x: Option<usize>) -> CResult<V<'static>> {
    match x {
        Some(x) => u(x),
        None => Ok(V::Null),
    }
}
fn opt_d(x: &Option<Dyadic>) -> V<'_> {
    x.as_ref().map_or(V::Null, V::D)
}
fn ds(x: &[Dyadic]) -> V<'_> {
    V::List(x.iter().map(V::D).collect())
}
fn words(x: &[u64]) -> V<'_> {
    V::List(x.iter().copied().map(V::U).collect())
}
fn pins(x: &SourcePins) -> V<'_> {
    V::Map(vec![
        ("model", V::Bytes(&x.model)),
        ("public", V::Bytes(&x.public)),
        ("root_state_provenance", V::Bytes(&x.state)),
    ])
}
fn exact_refusal(e: &Refusal) -> V<'static> {
    V::U(match e {
        Refusal::NonFinite => 0,
        Refusal::BitCap => 1,
        Refusal::ExponentCap => 2,
        Refusal::LimbBudget => 3,
        Refusal::OperationBudget => 4,
        Refusal::CounterOverflow => 5,
        Refusal::InternalInvariant => 6,
    })
}
fn rn_error(e: &rn::Error) -> V<'_> {
    let (tag, value) = match e {
        rn::Error::NonFinite => (0, V::Null),
        rn::Error::ZeroDenominator => (1, V::Null),
        rn::Error::RoundedOverflow => (2, V::Null),
        rn::Error::OperationBudget => (3, V::Null),
        rn::Error::BitBudget => (4, V::Null),
        rn::Error::CounterOverflow => (5, V::Null),
        rn::Error::InternalInvariant => (6, V::Null),
        rn::Error::Exact(x) => (7, exact_refusal(x)),
    };
    V::List(vec![V::U(tag), value])
}
fn interface_error(e: &interface::Error) -> V<'_> {
    match e {
        interface::Error::RN(x) => V::List(vec![V::U(0), rn_error(x)]),
        interface::Error::Source(s) => V::List(vec![V::U(1), V::Text(s)]),
        interface::Error::PrefixCap => V::List(vec![V::U(2), V::Null]),
    }
}
fn tree_error(e: &Error) -> V<'_> {
    match e {
        Error::Exact(x) => V::List(vec![V::U(0), exact_refusal(x)]),
        Error::RN(x) => V::List(vec![V::U(1), rn_error(x)]),
        Error::Interface(x) => V::List(vec![V::U(2), interface_error(x)]),
        Error::Structural(s) => V::List(vec![V::U(3), V::Text(s)]),
        Error::CounterOverflow => V::List(vec![V::U(4), V::Null]),
    }
}
fn exact_work(x: &Work) -> V<'_> {
    V::Map(vec![
        ("operations_attempted", V::U(x.operations_attempted)),
        ("operations_returned", V::U(x.operations_returned)),
        (
            "limb_iterations_attempted",
            V::U(x.limb_iterations_attempted),
        ),
        ("limb_iterations_admitted", V::U(x.limb_iterations_admitted)),
    ])
}
fn literal_work(x: &rn::Work) -> V<'_> {
    let last = match &x.last {
        None => V::Null,
        Some(last) => V::Map(vec![
            ("index", V::U(last.index)),
            ("operator", V::Text(last.operator)),
            ("left", V::U(last.left)),
            ("right", opt_u(last.right)),
            ("stage", V::Text(last.stage)),
            ("returned_word", opt_u(last.returned_word)),
            ("error", last.error.as_ref().map_or(V::Null, rn_error)),
        ]),
    };
    V::Map(vec![
        ("attempted", V::U(x.attempted)),
        ("returned", V::U(x.returned)),
        ("bit_visits_attempted", V::U(x.bit_visits_attempted)),
        ("bit_visits_admitted", V::U(x.bit_visits_admitted)),
        ("integer_ratio_steps", V::U(x.integer_ratio_steps)),
        ("nested_exact", exact_work(&x.exact)),
        ("last", last),
    ])
}
fn tree_counts(c: &Counts) -> V<'_> {
    V::Map(vec![
        ("compile_calls_attempted", V::U(c.compile_calls_attempted)),
        ("compile_calls_completed", V::U(c.compile_calls_completed)),
        ("nodes_attempted", V::U(c.nodes_attempted)),
        ("nodes_returned", V::U(c.nodes_returned)),
        ("continuations_attempted", V::U(c.continuations_attempted)),
        ("continuations_returned", V::U(c.continuations_returned)),
        ("edges_attempted", V::U(c.edges_attempted)),
        ("edges_returned", V::U(c.edges_returned)),
        (
            "evaluation_calls_attempted",
            V::U(c.evaluation_calls_attempted),
        ),
        (
            "evaluation_calls_completed",
            V::U(c.evaluation_calls_completed),
        ),
        ("activations_attempted", V::U(c.activations_attempted)),
        ("activations_returned", V::U(c.activations_returned)),
        (
            "branch_evaluations_attempted",
            V::U(c.branch_evaluations_attempted),
        ),
        (
            "branch_evaluations_returned",
            V::U(c.branch_evaluations_returned),
        ),
    ])
}
fn controller(c: &Controller) -> V<'_> {
    let history = c
        .history
        .iter()
        .map(|o| {
            V::Map(vec![
                ("source_tick", V::U(o.source_tick as u64)),
                ("observation_tick", V::U(o.observation_tick as u64)),
                ("value", V::U(o.value as u64)),
                ("reliability_word", V::U(o.reliability_word)),
            ])
        })
        .collect();
    V::Map(vec![
        ("tick", V::U(c.tick as u64)),
        ("budget", V::U(c.budget as u64)),
        ("broken", V::Bool(c.broken)),
        (
            "pending",
            c.pending.map_or(V::Null, |(s, d)| {
                V::List(vec![V::U(s as u64), V::U(d as u64)])
            }),
        ),
        ("last_symbol", V::I(c.last_symbol as i64)),
        ("last_reliability_word", V::U(c.last_reliability_word)),
        ("elapsed_word", V::U(c.elapsed_word)),
        ("charges_word", V::U(c.charges_word)),
        ("terminal", V::Bool(c.terminal)),
        ("submitted", c.submitted.map_or(V::Null, |s| V::U(s as u64))),
        ("history", V::List(history)),
    ])
}
fn recipe(r: &crate::law_adapter::ChargeRecipe) -> V<'_> {
    V::Map(vec![
        ("old_charges_word", V::U(r.old_charges_word)),
        ("old_elapsed_word", V::U(r.old_elapsed_word)),
        ("extra_fee_word", opt_u(r.extra_fee_word)),
        ("latency_word", V::U(r.latency_word)),
        ("duration_word", V::U(r.duration_word)),
    ])
}
fn outcome(o: Outcome) -> V<'static> {
    match o {
        Outcome::NoDue => V::List(vec![V::U(0)]),
        Outcome::Failure => V::List(vec![V::U(1)]),
        Outcome::Success(y) => V::List(vec![V::U(2), V::U(y as u64)]),
    }
}
fn node(n: &NodeRecord) -> CResult<V<'_>> {
    let mut actions = Vec::new();
    for a in &n.continuations {
        let mut branches = Vec::new();
        for e in &a.branches {
            branches.push(V::Map(vec![
                ("outcome", outcome(e.outcome)),
                ("child_attempted_index", u(e.child_attempted_index)?),
                ("child", opt_usize(e.child)?),
            ]));
        }
        actions.push(V::Map(vec![
            ("action", V::U(a.action as u64)),
            ("source_recipe", recipe(&a.source_recipe)),
            (
                "literal_fee_trace",
                a.literal_fee_trace.as_ref().map_or(V::Null, |w| words(w)),
            ),
            ("literal_edge_fee_word", opt_u(a.literal_edge_fee_word)),
            ("exact_edge_fee", opt_d(&a.exact_edge_fee)),
            ("branches", V::List(branches)),
            ("complete", V::Bool(a.complete)),
        ]));
    }
    Ok(V::Map(vec![
        ("index", u(n.index)?),
        ("controller", controller(&n.controller)),
        (
            "legal",
            V::List(n.legal.iter().copied().map(V::Bool).collect()),
        ),
        ("continuations", V::List(actions)),
        ("complete", V::Bool(n.complete)),
    ]))
}
fn literal_prefix(p: &interface::Prefix) -> CResult<V<'_>> {
    let stages = p
        .returned
        .iter()
        .map(|s| {
            V::Map(vec![
                ("label", V::Text(s.label)),
                ("tick", V::U(s.tick as u64)),
                ("words", words(&s.words)),
            ])
        })
        .collect();
    Ok(V::Map(vec![
        ("phase", V::Text(p.phase)),
        ("tick", V::U(p.tick as u64)),
        ("coordinate", u(p.coordinate)?),
        ("current_accumulator", opt_u(p.current_accumulator)),
        ("current_output", words(&p.current_output)),
        ("returned", V::List(stages)),
    ]))
}
fn law_meta(p: &LawPrefix) -> CResult<V<'_>> {
    Ok(V::Map(vec![
        ("phase", V::Text(p.phase)),
        ("tick", u(p.tick)?),
        ("row", u(p.row)?),
        ("column", u(p.column)?),
        ("zero", opt_d(&p.zero)),
        ("one", opt_d(&p.one)),
        ("two", opt_d(&p.two)),
        ("failure", opt_d(&p.failure)),
        ("success", opt_d(&p.success)),
        ("confusion", ds(&p.confusion)),
        ("reliability", ds(&p.reliability)),
        ("complement", ds(&p.complement)),
        ("current_product", opt_d(&p.current_product)),
        ("current_sum", opt_d(&p.current_sum)),
        ("tables", u(p.tables.len())?),
        ("emission_pairs", u(p.emission_pairs.len())?),
        ("success_factor_ticks", u(p.success_factors.len())?),
        ("forecasts", u(p.forecast.len())?),
        ("complete", V::Bool(p.complete)),
    ]))
}

struct Charts<'a> {
    // In-process pointer keys are never serialized. IDs use first encounter in
    // activation/branch order, not pointer ordering or content-based memoization.
    ids: BTreeMap<usize, u32>,
    values: Vec<&'a Arc<Vec<Dyadic>>>,
}
impl<'a> Charts<'a> {
    fn new() -> Self {
        Self {
            ids: BTreeMap::new(),
            values: Vec::new(),
        }
    }
    fn add(&mut self, v: &'a Arc<Vec<Dyadic>>) -> CResult<()> {
        let key = Arc::as_ptr(v) as usize;
        if !self.ids.contains_key(&key) {
            limited(self.values.len() + 1, CHART_CAP, "CHART_POOL_CAP")?;
            let id = u32::try_from(self.values.len()).map_err(|_| CodecError::CounterOverflow)?;
            self.values.push(v);
            self.ids.insert(key, id);
        }
        Ok(())
    }
    fn id(&self, v: &Arc<Vec<Dyadic>>) -> CResult<V<'static>> {
        self.ids
            .get(&(Arc::as_ptr(v) as usize))
            .copied()
            .map(|id| V::U(id as u64))
            .ok_or(CodecError::Shape("CHART_REFERENCE"))
    }
}
fn activation<'a>(a: &'a Activation, charts: &Charts<'_>) -> CResult<V<'a>> {
    let mut branches = Vec::new();
    for b in &a.branches {
        branches.push(V::Map(vec![
            ("action", V::U(b.action as u64)),
            ("ordinal", u(b.ordinal)?),
            ("outcome", outcome(b.outcome)),
            ("child_node", u(b.child_node)?),
            (
                "child_activation_attempted_index",
                opt_usize(b.child_activation_attempted_index)?,
            ),
            ("child_activation", opt_usize(b.child_activation)?),
            (
                "child_chart_id",
                match &b.child_chart {
                    Some(c) => charts.id(c)?,
                    None => V::Null,
                },
            ),
            ("child_value", opt_d(&b.child_value)),
            ("fee_times_child_b", opt_d(&b.fee_times_child_b)),
            ("charged_value", opt_d(&b.charged_value)),
            ("cumulative_action_value", opt_d(&b.cumulative_action_value)),
            ("complete", V::Bool(b.complete)),
        ]));
    }
    Ok(V::Map(vec![
        ("node", u(a.node)?),
        ("chart_id", charts.id(&a.chart)?),
        ("phase", V::Text(a.phase)),
        ("row", u(a.row)?),
        ("column", u(a.column)?),
        ("advanced_mass", ds(&a.advanced_mass)),
        ("terminal_positive_mass", opt_d(&a.terminal_positive_mass)),
        ("terminal_twice_positive", opt_d(&a.terminal_twice_positive)),
        (
            "action_values",
            V::List(a.action_values.iter().map(opt_d).collect()),
        ),
        ("current_product", opt_d(&a.current_product)),
        ("current_sum", opt_d(&a.current_sum)),
        ("branches", V::List(branches)),
        (
            "selected_action",
            a.selected_action.map_or(V::Null, |x| V::U(x as u64)),
        ),
        ("value", opt_d(&a.value)),
        ("complete", V::Bool(a.complete)),
    ]))
}
fn shape<'a>(snapshot: &'a Snapshot<'_>) -> CResult<Charts<'a>> {
    if let Some(raw) = snapshot.original_capsule {
        limited(raw.len(), BYTE_STRING_CAP, "CAPSULE_BYTES")?;
    }
    let c = snapshot.compile_prefix;
    let l = &c.law;
    limited(l.confusion.len(), 4, "LAW_CONFUSION")?;
    limited(l.reliability.len(), 6, "LAW_RELIABILITY")?;
    limited(l.complement.len(), 6, "LAW_COMPLEMENT")?;
    limited(l.tables.len(), 6, "LAW_TABLES")?;
    for table in &l.tables {
        limited(table.len(), 1089, "LAW_TABLE_SIZE")?;
    }
    limited(l.emission_pairs.len(), 6, "LAW_EMISSIONS")?;
    for row in &l.emission_pairs {
        limited(row.len(), 4, "LAW_EMISSION_SIZE")?;
    }
    limited(l.success_factors.len(), 6, "LAW_FACTORS")?;
    for tick in &l.success_factors {
        limited(tick.len(), 2, "LAW_FACTOR_SYMBOLS")?;
        for row in tick {
            limited(row.len(), 33, "LAW_FACTOR_SIZE")?;
        }
    }
    limited(l.forecast.len(), 7, "LAW_FORECAST")?;
    for row in &l.forecast {
        limited(row.len(), 33, "LAW_FORECAST_SIZE")?;
    }
    limited(
        c.current_literal_fee.current_output.len(),
        5,
        "LITERAL_FEE_WORDS",
    )?;
    limited(
        c.current_literal_fee.returned.len(),
        1,
        "ONE_LITERAL_FEE_TRACE",
    )?;
    for s in &c.current_literal_fee.returned {
        limited(s.words.len(), 5, "LITERAL_TRACE_SIZE")?;
    }
    for nodes in [
        Some(c.nodes.as_slice()),
        snapshot.program.map(|p| p.nodes.as_slice()),
    ]
    .into_iter()
    .flatten()
    {
        limited(nodes.len(), NODE_CAP, "NODES")?;
        let mut actions = 0usize;
        let mut edges = 0usize;
        for n in nodes {
            limited(n.controller.history.len(), 3, "CONTROLLER_HISTORY")?;
            limited(n.continuations.len(), 2, "CONTINUATIONS_PER_NODE")?;
            actions = actions
                .checked_add(n.continuations.len())
                .ok_or(CodecError::CounterOverflow)?;
            for a in &n.continuations {
                limited(a.branches.len(), 3, "BRANCHES_PER_ACTION")?;
                edges = edges
                    .checked_add(a.branches.len())
                    .ok_or(CodecError::CounterOverflow)?;
            }
        }
        limited(actions, CONTINUATION_CAP, "CONTINUATIONS")?;
        limited(edges, EDGE_CAP, "EDGES")?;
    }
    if let Some(p) = snapshot.program {
        limited(p.exact.tables.len(), 6, "PROGRAM_TABLES")?;
        for row in &p.exact.tables {
            limited(row.len(), 1089, "PROGRAM_TABLE_SIZE")?;
        }
        limited(p.exact.success_factors.len(), 6, "PROGRAM_FACTORS")?;
        for tick in &p.exact.success_factors {
            limited(tick.len(), 2, "PROGRAM_SYMBOLS")?;
            for row in tick {
                limited(row.len(), 33, "PROGRAM_FACTOR_SIZE")?;
            }
        }
        limited(p.exact.forecast.len(), 7, "PROGRAM_FORECAST")?;
        for row in &p.exact.forecast {
            limited(row.len(), 33, "PROGRAM_FORECAST_SIZE")?;
        }
    }
    let mut charts = Charts::new();
    if let Some(p) = snapshot.evaluation_prefix {
        limited(p.root_words_decoded.len(), 34, "ROOT_WORDS")?;
        limited(p.pending_child_chart.len(), 34, "PENDING_CHART")?;
        limited(p.activations.len(), NODE_CAP, "ACTIVATIONS")?;
        let mut branches = 0usize;
        let mut advanced = 0usize;
        let mut q = 0usize;
        for a in &p.activations {
            limited(a.chart.len(), 34, "ACTIVATION_CHART")?;
            charts.add(&a.chart)?;
            limited(a.advanced_mass.len(), 33, "ADVANCED_MASS")?;
            advanced = advanced
                .checked_add(a.advanced_mass.len())
                .ok_or(CodecError::CounterOverflow)?;
            q = q
                .checked_add(a.action_values.iter().filter(|x| x.is_some()).count())
                .ok_or(CodecError::CounterOverflow)?;
            limited(a.branches.len(), 4, "BRANCHES_PER_ACTIVATION")?;
            branches = branches
                .checked_add(a.branches.len())
                .ok_or(CodecError::CounterOverflow)?;
            for b in &a.branches {
                if let Some(chart) = &b.child_chart {
                    limited(chart.len(), 34, "CHILD_CHART")?;
                    charts.add(chart)?;
                }
            }
        }
        limited(advanced, 555 * 33, "ALL_ADVANCED_MASS")?;
        limited(q, 5061, "ALL_LEGAL_Q")?;
        limited(branches, EDGE_CAP, "BRANCH_EVALUATIONS")?;
    }
    Ok(charts)
}

struct Builder<'a> {
    out: &'a mut Vec<u8>,
    work: &'a mut CodecWork,
}
impl<'a> Builder<'a> {
    fn bytes(&mut self, raw: &[u8], dyadic: bool) -> CResult<()> {
        let next = self
            .out
            .len()
            .checked_add(raw.len())
            .ok_or(CodecError::CounterOverflow)?;
        if next > FRAME_CAP {
            return Err(CodecError::FrameCap);
        }
        let meta = self
            .work
            .metadata_bytes_built
            .checked_add(if dyadic { 0 } else { raw.len() as u64 })
            .ok_or(CodecError::CounterOverflow)?;
        if meta > METADATA_CAP {
            return Err(CodecError::MetadataCap);
        }
        let payload = self
            .work
            .payload_bytes_built
            .checked_add(raw.len() as u64)
            .ok_or(CodecError::CounterOverflow)?;
        self.out.extend_from_slice(raw);
        self.work.metadata_bytes_built = meta;
        self.work.payload_bytes_built = payload;
        Ok(())
    }
    fn atom(&mut self, v: &V<'_>, depth: usize) -> CResult<()> {
        add(&mut self.work.atoms_attempted, 1)?;
        if self.work.atoms_attempted > ATOM_CAP {
            return Err(CodecError::AtomCap);
        }
        if depth > DEPTH_CAP {
            return Err(CodecError::DepthCap);
        }
        match v {
            V::Null => self.bytes(&[0], false)?,
            V::Bool(x) => self.bytes(&[1, u8::from(*x)], false)?,
            V::U(x) => {
                self.bytes(&[2], false)?;
                self.bytes(&x.to_le_bytes(), false)?;
            }
            V::I(x) => {
                self.bytes(&[3], false)?;
                self.bytes(&x.to_le_bytes(), false)?;
            }
            V::Bytes(x) => {
                limited(x.len(), BYTE_STRING_CAP, "BYTE_STRING")?;
                self.bytes(&[4], false)?;
                self.bytes(&(x.len() as u32).to_le_bytes(), false)?;
                self.bytes(x, false)?;
            }
            V::Text(x) => {
                limited(x.len(), TEXT_CAP, "TEXT")?;
                self.bytes(&[5], false)?;
                self.bytes(&(x.len() as u16).to_le_bytes(), false)?;
                self.bytes(x.as_bytes(), false)?;
            }
            V::D(x) => {
                add(&mut self.work.dyadics_attempted, 1)?;
                if self.work.dyadics_attempted > DYADIC_CAP {
                    return Err(CodecError::ScalarCap);
                }
                let (negative, exponent, limbs) = x.components();
                canonical(negative, exponent, limbs)?;
                self.bytes(&[6, u8::from(negative)], true)?;
                self.bytes(&exponent.to_le_bytes(), true)?;
                self.bytes(&(limbs.len() as u16).to_le_bytes(), true)?;
                for word in limbs {
                    self.bytes(&word.to_le_bytes(), true)?;
                    add(&mut self.work.limbs_encoded, 1)?;
                }
                add(&mut self.work.dyadics_returned, 1)?;
            }
            V::List(xs) => {
                limited(xs.len(), 1089, "ATOM_LIST")?;
                self.bytes(&[7], false)?;
                self.bytes(&(xs.len() as u32).to_le_bytes(), false)?;
                for x in xs {
                    self.atom(x, depth + 1)?;
                }
            }
            V::Map(xs) => {
                limited(xs.len(), 64, "ATOM_MAP")?;
                self.bytes(&[8], false)?;
                self.bytes(&(xs.len() as u16).to_le_bytes(), false)?;
                let mut seen = std::collections::BTreeSet::new();
                for (key, x) in xs {
                    if !seen.insert(*key) {
                        return Err(CodecError::Shape("DUPLICATE_KEY"));
                    }
                    self.atom(&V::Text(key), depth + 1)?;
                    self.atom(x, depth + 1)?;
                }
            }
        }
        add(&mut self.work.atoms_encoded, 1)?;
        Ok(())
    }
}
fn canonical(negative: bool, exponent: i32, limbs: &[u32]) -> CResult<()> {
    limited(limbs.len(), 1024, "DYADIC_LIMBS")?;
    if exponent.unsigned_abs() > 32768 {
        return Err(CodecError::Shape("DYADIC_EXPONENT"));
    }
    if limbs.is_empty() {
        if negative || exponent != 0 {
            return Err(CodecError::Shape("CANONICAL_ZERO"));
        }
    } else if limbs.last().copied() == Some(0) || limbs[0] & 1 == 0 {
        return Err(CodecError::Shape("CANONICAL_DYADIC"));
    }
    Ok(())
}
fn put<W: Write>(
    writer: &mut W,
    raw: &[u8],
    confirmed: &mut usize,
    work: &mut CodecWork,
) -> CResult<()> {
    while *confirmed < raw.len() {
        let remainder = &raw[*confirmed..];
        let prospective = work
            .wire_bytes_confirmed
            .checked_add(remainder.len() as u64)
            .ok_or(CodecError::CounterOverflow)?;
        if prospective > WIRE_CAP {
            return Err(CodecError::WireCap);
        }
        add(&mut work.io_calls_attempted, 1)?;
        add(&mut work.io_bytes_requested, remainder.len() as u64)?;
        let written = writer
            .write(remainder)
            .map_err(|e| CodecError::Io { kind: e.kind() })?;
        add(&mut work.io_calls_returned, 1)?;
        if written == 0 {
            return Err(CodecError::Io {
                kind: io::ErrorKind::WriteZero,
            });
        }
        if written > remainder.len() {
            return Err(CodecError::Shape("WRITE_RETURN_LENGTH"));
        }
        *confirmed = confirmed
            .checked_add(written)
            .ok_or(CodecError::CounterOverflow)?;
        add(&mut work.wire_bytes_confirmed, written as u64)?;
    }
    Ok(())
}
fn emit<W: Write>(
    writer: &mut W,
    p: &mut WritePrefix,
    kind: u16,
    index: usize,
    value: V<'_>,
) -> CResult<()> {
    p.phase = "BUILD_FRAME";
    p.frame_kind = kind;
    p.frame_index = u32::try_from(index).map_err(|_| CodecError::CounterOverflow)?;
    p.current_header.clear();
    p.current_payload.clear();
    p.current_header_confirmed = 0;
    p.current_payload_confirmed = 0;
    add(&mut p.work.frames_attempted, 1)?;
    if p.work.frames_attempted > FRAME_COUNT_CAP {
        return Err(CodecError::Shape("FRAME_COUNT"));
    }
    Builder {
        out: &mut p.current_payload,
        work: &mut p.work,
    }
    .atom(&value, 0)?;
    add(&mut p.work.frames_built, 1)?;
    let payload_len = u32::try_from(p.current_payload.len()).map_err(|_| CodecError::FrameCap)?;
    p.current_header.extend_from_slice(&kind.to_le_bytes());
    p.current_header.extend_from_slice(&0_u16.to_le_bytes());
    p.current_header
        .extend_from_slice(&p.frame_index.to_le_bytes());
    p.current_header
        .extend_from_slice(&payload_len.to_le_bytes());
    let prospective = p
        .work
        .wire_bytes_confirmed
        .checked_add(12 + payload_len as u64)
        .ok_or(CodecError::CounterOverflow)?;
    if prospective > WIRE_CAP {
        return Err(CodecError::WireCap);
    }
    p.phase = "WRITE_HEADER";
    put(
        writer,
        &p.current_header,
        &mut p.current_header_confirmed,
        &mut p.work,
    )?;
    p.phase = "WRITE_PAYLOAD";
    put(
        writer,
        &p.current_payload,
        &mut p.current_payload_confirmed,
        &mut p.work,
    )?;
    add(&mut p.work.frames_returned, 1)?;
    p.phase = "FRAME_RETURNED";
    Ok(())
}
fn nested_dyadics<W: Write>(
    writer: &mut W,
    p: &mut WritePrefix,
    kind: u16,
    rows: &[Vec<Dyadic>],
) -> CResult<()> {
    for (index, row) in rows.iter().enumerate() {
        emit(writer, p, kind, index, ds(row))?;
    }
    Ok(())
}
fn factors<W: Write>(
    writer: &mut W,
    p: &mut WritePrefix,
    kind: u16,
    ticks: &[Vec<Vec<Dyadic>>],
) -> CResult<()> {
    for (t, tick) in ticks.iter().enumerate() {
        for (y, row) in tick.iter().enumerate() {
            emit(writer, p, kind, 2 * t + y, ds(row))?;
        }
    }
    Ok(())
}

/// Serialize one immutable snapshot, successful or failed. The snapshot includes
/// the returned Program as well as the compile prefix rather than assuming they
/// still match. Reentry refuses; no writer is reopened and no retry is performed.
/// Flush is not fsync. Success is a wire result, never a science/owner verdict.
pub fn write_snapshot<W: Write>(
    writer: &mut W,
    snapshot: &Snapshot<'_>,
    p: &mut WritePrefix,
) -> CResult<()> {
    if p.started
        || p.complete
        || p.rejected_reentry
        || !p.phase.is_empty()
        || p.frame_kind != 0
        || p.frame_index != 0
        || p.error.is_some()
        || !p.current_header.is_empty()
        || !p.current_payload.is_empty()
        || p.magic_confirmed != 0
        || p.current_header_confirmed != 0
        || p.current_payload_confirmed != 0
        || p.work != CodecWork::default()
    {
        p.rejected_reentry = true;
        return Err(CodecError::Reentry);
    }
    p.started = true;
    p.phase = "SHAPE_AND_CHART_REGISTRY";
    let result: CResult<()> = (|| {
        let charts = shape(snapshot)?;
        let c = snapshot.compile_prefix;
        p.phase = "WRITE_MAGIC";
        put(writer, WIRE_MAGIC, &mut p.magic_confirmed, &mut p.work)?;
        let original_chart = snapshot.original_root_chart.map_or(V::Null, |c| {
            let (mass, b) = c.words();
            V::Map(vec![("mass_words", words(mass)), ("b_word", V::U(b))])
        });
        emit(
            writer,
            p,
            1,
            0,
            V::Map(vec![
                ("profile", V::Text(PROFILE)),
                (
                    "capsule_original_bytes",
                    snapshot.original_capsule.map_or(V::Null, V::Bytes),
                ),
                ("root_chart_original_words", original_chart),
                (
                    "source_pins_role",
                    V::Text("root provenance anchors; not derived-controller hashes"),
                ),
                ("scientific_authority", V::Bool(false)),
                ("external_input_authentication", V::Bool(false)),
                ("durability_or_tree_cleanup", V::Bool(false)),
                ("whole_byte_hash_required_from_owner", V::Bool(true)),
                ("compile_prefix_present", V::Bool(true)),
                ("program_present", V::Bool(snapshot.program.is_some())),
                (
                    "evaluation_prefix_present",
                    V::Bool(snapshot.evaluation_prefix.is_some()),
                ),
                ("evaluation_present", V::Bool(snapshot.evaluation.is_some())),
            ]),
        )?;
        emit(
            writer,
            p,
            2,
            0,
            V::Map(vec![
                ("exact", exact_work(&snapshot.budget.exact)),
                ("literal_fee", literal_work(&snapshot.budget.literal_fee)),
                ("tree_counts", tree_counts(&snapshot.budget.counts)),
                (
                    "default_limits_are_source_claim_not_private_Work_reflection",
                    V::Bool(true),
                ),
                (
                    "default_wide_limits",
                    V::List(vec![
                        V::U(32768),
                        V::U(32768),
                        V::U(3_000_000),
                        V::U(1_000_000_000),
                    ]),
                ),
                (
                    "default_literal_limits",
                    V::List(vec![V::U(6000), V::U(8_000_000)]),
                ),
            ]),
        )?;
        emit(
            writer,
            p,
            3,
            0,
            V::Map(vec![
                ("phase", V::Text(c.phase)),
                ("current_node", u(c.current_node)?),
                ("current_action", V::U(c.current_action as u64)),
                ("current_branch", u(c.current_branch)?),
                (
                    "literal_fee_prefix",
                    literal_prefix(&c.current_literal_fee)?,
                ),
                ("nodes", u(c.nodes.len())?),
                ("complete", V::Bool(c.complete)),
                ("error", c.error.as_ref().map_or(V::Null, tree_error)),
            ]),
        )?;
        emit(writer, p, 4, 0, law_meta(&c.law)?)?;
        nested_dyadics(writer, p, 5, &c.law.tables)?;
        nested_dyadics(writer, p, 6, &c.law.emission_pairs)?;
        factors(writer, p, 7, &c.law.success_factors)?;
        nested_dyadics(writer, p, 8, &c.law.forecast)?;
        for (i, n) in c.nodes.iter().enumerate() {
            emit(writer, p, 9, i, node(n)?)?;
        }
        if let Some(program) = snapshot.program {
            emit(
                writer,
                p,
                10,
                0,
                V::Map(vec![
                    ("sources", pins(&program.sources)),
                    ("nodes", u(program.nodes.len())?),
                    ("zero", V::D(&program.exact.zero)),
                    ("two", V::D(&program.exact.two)),
                    ("failure", V::D(&program.exact.failure)),
                    ("tables", u(program.exact.tables.len())?),
                    (
                        "success_factor_ticks",
                        u(program.exact.success_factors.len())?,
                    ),
                    ("forecasts", u(program.exact.forecast.len())?),
                    ("source_or_f64_or_quality_authority", V::Bool(false)),
                ]),
            )?;
            nested_dyadics(writer, p, 11, &program.exact.tables)?;
            factors(writer, p, 12, &program.exact.success_factors)?;
            nested_dyadics(writer, p, 13, &program.exact.forecast)?;
            for (i, n) in program.nodes.iter().enumerate() {
                emit(writer, p, 14, i, node(n)?)?;
            }
        } else {
            emit(writer, p, 10, 0, V::Null)?;
        }
        for (id, chart) in charts.values.iter().enumerate() {
            emit(writer, p, 15, id, ds(chart.as_ref()))?;
        }
        if let Some(e) = snapshot.evaluation_prefix {
            emit(
                writer,
                p,
                16,
                0,
                V::Map(vec![
                    ("phase", V::Text(e.phase)),
                    ("current_node", u(e.current_node)?),
                    ("current_action", V::U(e.current_action as u64)),
                    ("current_branch", u(e.current_branch)?),
                    ("root_words_decoded", ds(&e.root_words_decoded)),
                    ("pending_child_chart", ds(&e.pending_child_chart)),
                    ("pending_child_b", opt_d(&e.pending_child_b)),
                    ("activations", u(e.activations.len())?),
                    ("chart_pool", u(charts.values.len())?),
                    ("complete", V::Bool(e.complete)),
                    ("error", e.error.as_ref().map_or(V::Null, tree_error)),
                ]),
            )?;
            for (i, a) in e.activations.iter().enumerate() {
                emit(writer, p, 17, i, activation(a, &charts)?)?;
            }
        } else {
            emit(writer, p, 16, 0, V::Null)?;
        }
        if let Some(e) = snapshot.evaluation {
            emit(
                writer,
                p,
                18,
                0,
                V::Map(vec![
                    (
                        "initial_action_values",
                        V::List(e.initial_action_values.iter().map(opt_d).collect()),
                    ),
                    ("initial_action", V::U(e.initial_action as u64)),
                    ("initial_value", V::D(&e.initial_value)),
                    ("sources", pins(&e.source_pins)),
                    ("source_or_f64_or_quality_authority", V::Bool(false)),
                ]),
            )?;
        } else {
            emit(writer, p, 18, 0, V::Null)?;
        }
        let before_end = V::Map(vec![
            ("frames_before_end", V::U(p.work.frames_returned)),
            ("wire_bytes_before_end", V::U(p.work.wire_bytes_confirmed)),
            ("dyadics_before_end", V::U(p.work.dyadics_returned)),
            ("limbs_before_end", V::U(p.work.limbs_encoded)),
            ("snapshot_wire_complete", V::Bool(true)),
            ("science_complete_or_accepted", V::Bool(false)),
            ("fsync_or_external_whole_hash_complete", V::Bool(false)),
        ]);
        emit(writer, p, END, 0, before_end)?;
        p.phase = "FLUSH";
        add(&mut p.work.flush_attempted, 1)?;
        writer
            .flush()
            .map_err(|e| CodecError::Io { kind: e.kind() })?;
        add(&mut p.work.flush_returned, 1)?;
        Ok(())
    })();
    match &result {
        Ok(()) => {
            p.phase = "WIRE_RETURNED_NOT_DURABILITY";
            p.complete = true;
        }
        Err(error) => {
            p.error = Some(error.clone());
        }
    }
    result
}

/// The reader returns inert records only. It cannot construct Program, Chart33,
/// LawCapsule33 or a scientific certificate from archive bytes.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ReadValue {
    Null,
    Bool(bool),
    U(u64),
    I(i64),
    Bytes(Vec<u8>),
    Text(String),
    Dyadic {
        negative: bool,
        exponent: i32,
        limbs_le: Vec<u32>,
    },
    List(Vec<ReadValue>),
    Map(Vec<(String, ReadValue)>),
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ReadFrame {
    pub kind: u16,
    pub index: u32,
    pub value: ReadValue,
}
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct ReadWork {
    pub io_calls_attempted: u64,
    pub io_calls_returned: u64,
    pub bytes_returned: u64,
    pub frames_attempted: u64,
    pub frames_parsed: u64,
    pub frames_delivered: u64,
    pub atoms_attempted: u64,
    pub atoms_parsed: u64,
    pub dyadics_attempted: u64,
    pub dyadics_parsed: u64,
    pub limbs_parsed: u64,
    pub payload_bytes_parsed: u64,
    pub dyadic_wire_bytes_parsed: u64,
    pub metadata_bytes_in_complete_frames: u64,
}
#[derive(Clone, Debug, Default)]
pub struct ReadPrefix {
    pub started: bool,
    pub complete: bool,
    pub rejected_reentry: bool,
    pub phase: &'static str,
    pub magic: Vec<u8>,
    pub current_header: Vec<u8>,
    pub current_payload: Vec<u8>,
    pub current_frame: Option<ReadFrame>,
    pub trailing_probe: Vec<u8>,
    pub parsed_bytes_in_current_payload: usize,
    pub error: Option<CodecError>,
    pub work: ReadWork,
}
struct Parser<'a> {
    raw: &'a [u8],
    cursor: usize,
    work: &'a mut ReadWork,
}
impl<'a> Parser<'a> {
    fn take(&mut self, count: usize) -> CResult<&'a [u8]> {
        let end = self
            .cursor
            .checked_add(count)
            .ok_or(CodecError::CounterOverflow)?;
        let raw = self
            .raw
            .get(self.cursor..end)
            .ok_or(CodecError::Truncated)?;
        self.cursor = end;
        add(&mut self.work.payload_bytes_parsed, count as u64)?;
        Ok(raw)
    }
    fn byte(&mut self) -> CResult<u8> {
        Ok(self.take(1)?[0])
    }
    fn u16(&mut self) -> CResult<u16> {
        let s = self.take(2)?;
        Ok(u16::from_le_bytes([s[0], s[1]]))
    }
    fn u32(&mut self) -> CResult<u32> {
        let s = self.take(4)?;
        Ok(u32::from_le_bytes([s[0], s[1], s[2], s[3]]))
    }
    fn u64(&mut self) -> CResult<u64> {
        let s = self.take(8)?;
        Ok(u64::from_le_bytes([
            s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7],
        ]))
    }
    fn atom(&mut self, depth: usize) -> CResult<ReadValue> {
        add(&mut self.work.atoms_attempted, 1)?;
        if self.work.atoms_attempted > ATOM_CAP {
            return Err(CodecError::AtomCap);
        }
        if depth > DEPTH_CAP {
            return Err(CodecError::DepthCap);
        }
        let atom_start = self.cursor;
        let value = match self.byte()? {
            0 => ReadValue::Null,
            1 => ReadValue::Bool(match self.byte()? {
                0 => false,
                1 => true,
                _ => return Err(CodecError::Shape("BOOLEAN")),
            }),
            2 => ReadValue::U(self.u64()?),
            3 => ReadValue::I(self.u64()? as i64),
            4 => {
                let length = self.u32()? as usize;
                limited(length, BYTE_STRING_CAP, "BYTE_STRING")?;
                ReadValue::Bytes(self.take(length)?.to_vec())
            }
            5 => {
                let length = self.u16()? as usize;
                limited(length, TEXT_CAP, "TEXT")?;
                let raw = self.take(length)?;
                ReadValue::Text(
                    std::str::from_utf8(raw)
                        .map_err(|_| CodecError::Shape("UTF8"))?
                        .to_owned(),
                )
            }
            6 => {
                add(&mut self.work.dyadics_attempted, 1)?;
                if self.work.dyadics_attempted > DYADIC_CAP {
                    return Err(CodecError::ScalarCap);
                }
                let negative = match self.byte()? {
                    0 => false,
                    1 => true,
                    _ => return Err(CodecError::Shape("DYADIC_SIGN")),
                };
                let exponent = self.u32()? as i32;
                let length = self.u16()? as usize;
                limited(length, 1024, "DYADIC_LIMBS")?;
                let mut limbs_le = Vec::with_capacity(length);
                for _ in 0..length {
                    limbs_le.push(self.u32()?);
                    add(&mut self.work.limbs_parsed, 1)?;
                }
                canonical(negative, exponent, &limbs_le)?;
                add(&mut self.work.dyadics_parsed, 1)?;
                add(
                    &mut self.work.dyadic_wire_bytes_parsed,
                    (self.cursor - atom_start) as u64,
                )?;
                ReadValue::Dyadic {
                    negative,
                    exponent,
                    limbs_le,
                }
            }
            7 => {
                let length = self.u32()? as usize;
                limited(length, 1089, "ATOM_LIST")?;
                let mut values = Vec::with_capacity(length);
                for _ in 0..length {
                    values.push(self.atom(depth + 1)?);
                }
                ReadValue::List(values)
            }
            8 => {
                let length = self.u16()? as usize;
                limited(length, 64, "ATOM_MAP")?;
                let mut values = Vec::with_capacity(length);
                let mut names = std::collections::BTreeSet::new();
                for _ in 0..length {
                    let key = match self.atom(depth + 1)? {
                        ReadValue::Text(key) => key,
                        _ => return Err(CodecError::Shape("MAP_KEY")),
                    };
                    if !names.insert(key.clone()) {
                        return Err(CodecError::Shape("DUPLICATE_KEY"));
                    }
                    values.push((key, self.atom(depth + 1)?));
                }
                ReadValue::Map(values)
            }
            _ => return Err(CodecError::Shape("ATOM_TAG")),
        };
        add(&mut self.work.atoms_parsed, 1)?;
        Ok(value)
    }
}
fn pull<R: Read>(
    reader: &mut R,
    out: &mut Vec<u8>,
    target: usize,
    work: &mut ReadWork,
) -> CResult<()> {
    // The vector contains exactly bytes actually returned by Read. Unread
    // zero-fill is never represented as an observed diagnostic prefix.
    while out.len() < target {
        let count = (target - out.len()).min(8192);
        if work
            .bytes_returned
            .checked_add(count as u64)
            .ok_or(CodecError::CounterOverflow)?
            > WIRE_CAP
        {
            return Err(CodecError::WireCap);
        }
        let mut buffer = [0_u8; 8192];
        add(&mut work.io_calls_attempted, 1)?;
        let n = reader
            .read(&mut buffer[..count])
            .map_err(|e| CodecError::Io { kind: e.kind() })?;
        add(&mut work.io_calls_returned, 1)?;
        if n == 0 {
            return Err(CodecError::Truncated);
        }
        if n > count {
            return Err(CodecError::Shape("READ_RETURN_LENGTH"));
        }
        out.extend_from_slice(&buffer[..n]);
        add(&mut work.bytes_returned, n as u64)?;
    }
    Ok(())
}
fn index_cap(kind: u16) -> CResult<u32> {
    Ok(match kind {
        1 | 2 | 3 | 4 | 10 | 16 | 18 | END => 0,
        5 | 6 | 11 => 5,
        7 | 12 => 11,
        8 | 13 => 6,
        9 | 14 | 17 => NODE_CAP as u32 - 1,
        15 => CHART_CAP as u32 - 1,
        _ => return Err(CodecError::Shape("FRAME_KIND")),
    })
}
fn map_u64(value: &ReadValue, name: &str) -> CResult<u64> {
    let map = match value {
        ReadValue::Map(x) => x,
        _ => return Err(CodecError::Shape("END_MAP")),
    };
    match map.iter().find(|(key, _)| key == name).map(|(_, v)| v) {
        Some(ReadValue::U(x)) => Ok(*x),
        _ => Err(CodecError::Shape("END_COUNTER")),
    }
}

/// Stream each complete inert frame to the caller exactly once. A callback
/// failure stops with that parsed frame and its raw bytes retained in p. A short
/// read/parse failure retains its exact current byte prefix and all work.
/// This is grammar/canonical-word verification, not source/semantic authority.
pub fn read_snapshot<R: Read, F>(reader: &mut R, p: &mut ReadPrefix, mut consume: F) -> CResult<()>
where
    F: FnMut(&ReadFrame) -> CResult<()>,
{
    if p.started
        || p.complete
        || p.rejected_reentry
        || !p.phase.is_empty()
        || !p.magic.is_empty()
        || !p.current_header.is_empty()
        || !p.current_payload.is_empty()
        || p.current_frame.is_some()
        || !p.trailing_probe.is_empty()
        || p.error.is_some()
        || p.parsed_bytes_in_current_payload != 0
        || p.work != ReadWork::default()
    {
        p.rejected_reentry = true;
        return Err(CodecError::Reentry);
    }
    p.started = true;
    p.phase = "READ_MAGIC";
    let result = (|| {
        pull(reader, &mut p.magic, 8, &mut p.work)?;
        if p.magic.as_slice() != WIRE_MAGIC {
            return Err(CodecError::Shape("WIRE_MAGIC"));
        }
        let mut previous_kind = 0_u16;
        let mut previous_index = 0_u32;
        let mut required = 0_u32;
        loop {
            p.phase = "READ_HEADER";
            p.current_header.clear();
            p.current_payload.clear();
            p.current_frame = None;
            p.parsed_bytes_in_current_payload = 0;
            let bytes_before = p.work.bytes_returned;
            let frames_before = p.work.frames_parsed;
            let dyadics_before = p.work.dyadics_parsed;
            let limbs_before = p.work.limbs_parsed;
            add(&mut p.work.frames_attempted, 1)?;
            if p.work.frames_attempted > FRAME_COUNT_CAP {
                return Err(CodecError::Shape("FRAME_COUNT"));
            }
            pull(reader, &mut p.current_header, 12, &mut p.work)?;
            let h = &p.current_header;
            let kind = u16::from_le_bytes([h[0], h[1]]);
            if h[2] != 0 || h[3] != 0 {
                return Err(CodecError::Shape("FRAME_RESERVED"));
            }
            let index = u32::from_le_bytes([h[4], h[5], h[6], h[7]]);
            let length = u32::from_le_bytes([h[8], h[9], h[10], h[11]]) as usize;
            if length > FRAME_CAP {
                return Err(CodecError::FrameCap);
            }
            if index > index_cap(kind)?
                || kind < previous_kind
                || (kind == previous_kind && index <= previous_index)
                || (previous_kind == 0 && kind != 1)
            {
                return Err(CodecError::Shape("ORDERED_FRAME_IDENTITY"));
            }
            if [1, 2, 3, 4, 10, 16, 18].contains(&kind) {
                required |= 1 << kind;
            }
            p.phase = "READ_PAYLOAD";
            pull(reader, &mut p.current_payload, length, &mut p.work)?;
            p.phase = "PARSE_PAYLOAD";
            let parsed = {
                let mut parser = Parser {
                    raw: &p.current_payload,
                    cursor: 0,
                    work: &mut p.work,
                };
                let parsed = parser.atom(0);
                p.parsed_bytes_in_current_payload = parser.cursor;
                parsed
            };
            let value = parsed?;
            p.work.metadata_bytes_in_complete_frames = p
                .work
                .payload_bytes_parsed
                .checked_sub(p.work.dyadic_wire_bytes_parsed)
                .ok_or(CodecError::CounterOverflow)?;
            if p.work.metadata_bytes_in_complete_frames > METADATA_CAP {
                return Err(CodecError::MetadataCap);
            }
            if p.parsed_bytes_in_current_payload != p.current_payload.len() {
                return Err(CodecError::Shape("PAYLOAD_TRAILING_BYTES"));
            }
            p.current_frame = Some(ReadFrame { kind, index, value });
            add(&mut p.work.frames_parsed, 1)?;
            if kind == END {
                let expected = [1, 2, 3, 4, 10, 16, 18]
                    .iter()
                    .fold(0_u32, |bits, k| bits | (1_u32 << *k));
                if required != expected || previous_kind != 18 {
                    return Err(CodecError::Shape("REQUIRED_FRAMES"));
                }
                let end = &p
                    .current_frame
                    .as_ref()
                    .ok_or(CodecError::Shape("PARSED_FRAME"))?
                    .value;
                if map_u64(end, "frames_before_end")? != frames_before
                    || map_u64(end, "wire_bytes_before_end")? != bytes_before
                    || map_u64(end, "dyadics_before_end")? != dyadics_before
                    || map_u64(end, "limbs_before_end")? != limbs_before
                {
                    return Err(CodecError::Shape("END_CENSUS"));
                }
            }
            if kind == END {
                break;
            }
            p.phase = "DELIVER_INERT_FRAME";
            consume(
                p.current_frame
                    .as_ref()
                    .ok_or(CodecError::Shape("PARSED_FRAME"))?,
            )?;
            add(&mut p.work.frames_delivered, 1)?;
            previous_kind = kind;
            previous_index = index;
        }
        p.phase = "EXACT_EOF";
        let mut extra = [0_u8; 1];
        add(&mut p.work.io_calls_attempted, 1)?;
        let n = reader
            .read(&mut extra)
            .map_err(|e| CodecError::Io { kind: e.kind() })?;
        add(&mut p.work.io_calls_returned, 1)?;
        if n > extra.len() {
            return Err(CodecError::Shape("READ_RETURN_LENGTH"));
        }
        if n != 0 {
            p.trailing_probe.extend_from_slice(&extra[..n]);
            add(&mut p.work.bytes_returned, n as u64)?;
            return Err(CodecError::TrailingBytes);
        }
        p.phase = "DELIVER_END_AFTER_EXACT_EOF";
        consume(
            p.current_frame
                .as_ref()
                .ok_or(CodecError::Shape("PARSED_END"))?,
        )?;
        add(&mut p.work.frames_delivered, 1)?;
        Ok(())
    })();
    match &result {
        Ok(()) => {
            p.phase = "WIRE_PARSED_NOT_SEMANTIC_AUTHORITY";
            p.complete = true;
        }
        Err(error) => {
            p.error = Some(error.clone());
        }
    }
    result
}
