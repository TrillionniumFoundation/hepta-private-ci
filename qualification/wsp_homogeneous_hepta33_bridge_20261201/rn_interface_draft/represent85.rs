//! DRAFT source-order renewal represent85. No host floating arithmetic or I/O.
//! This module deliberately does NOT call the older eager literal_filter.
//! A source-law borrow computes its own prior/history filter, public43 and
//! learned bank9. Exact homogeneous charts are a distinct refused input type.
use crate::law_adapter::Chart33;
use crate::law_adapter::Controller;
use crate::law_adapter::LawCapsule33;
use crate::law_adapter::Slot;
use crate::law_adapter::SourcePins;
use crate::literal64::Error as RnError;
use crate::literal64::LastOperation;
use crate::literal64::Work;
use crate::literal64::HALF;
use crate::literal64::ONE;
use crate::literal64::SIGN;
use crate::literal64::{self as rn};
use crate::public_features43::FeaturePrefix;
use crate::public_features43::{self as public43};

pub const DIMENSIONS: usize = 85;
pub const MAX_RETURNED_STAGES: usize = 48;
pub const MAX_STAGE_WORDS: usize = 85;
pub const MAX_SUCCESSFUL_LITERAL_CALLS: u64 = 14_217;
pub const SEMANTICS: &str = "renewal-source-order85-lazy-emission-ordered33-rn64-draft-v1";
type Result<T> = core::result::Result<T, Error>;

#[derive(Clone, Debug)]
pub enum Error {
    RN(RnError),
    Grid(crate::source_interface::Error),
    Public43(public43::Error),
    Source(&'static str),
    HomogeneousTargetIsNotDeploymentBelief,
    PrefixReused,
    CounterOverflow,
    PrefixCap,
}
impl From<RnError> for Error {
    fn from(error: RnError) -> Self {
        Self::RN(error)
    }
}

/// A homogeneous target is not accepted as already normalized source belief.
/// No public constructor accepts component arrays, teacher values or a bank.
#[derive(Clone, Copy, Debug)]
pub enum Input85<'a> {
    SourceLaw(&'a LawCapsule33),
    HomogeneousChart(&'a Chart33),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(usize)]
pub enum CallKind {
    Prior = 0,
    PastTransition,
    EmissionNoise,
    EmissionPair,
    EmissionSelection,
    ObservationProduct,
    Normalizer,
    Normalization,
    FilteredMass,
    Public43,
    FutureTransition,
    MaskForecast,
    LearnedBank,
    Assembly,
}
pub const CALL_KINDS: usize = 14;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct CallCensus {
    pub attempted: u64,
    /// All vector words exist, before finite/capacity/return gates.
    pub computed: u64,
    pub returned: u64,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ScalarSnapshot {
    pub attempted: u64,
    pub returned: u64,
    pub bit_visits_attempted: u64,
    pub bit_visits_admitted: u64,
    pub integer_ratio_steps: u64,
}
impl ScalarSnapshot {
    fn capture(work: &Work) -> Self {
        Self {
            attempted: work.attempted,
            returned: work.returned,
            bit_visits_attempted: work.bit_visits_attempted,
            bit_visits_admitted: work.bit_visits_admitted,
            integer_ratio_steps: work.integer_ratio_steps,
        }
    }
}

/// Every field used by this interface, including complete selected matrices and
/// the actual current controller. sources.state is a ROOT provenance anchor;
// it is not advertised as a hash of a derived controller serialization.
#[derive(Clone, Debug)]
pub struct InputSnapshot85 {
    pub sources: SourcePins,
    pub coordinates_words: [u64; 33],
    pub confusion_row_major_words: [u64; 4],
    pub slots: Vec<Slot>,
    pub prior_distance_word: u64,
    pub latency_word: u64,
    pub repair_word: u64,
    pub failure_word: u64,
    pub controller: Controller,
}

#[derive(Clone, Debug)]
pub struct RefusedHomogeneousWords {
    pub mass_words: [u64; 33],
    pub independent_b_word: u64,
}

#[derive(Clone, Copy, Debug)]
pub enum ScalarOperator {
    Add,
    Subtract,
    Multiply,
    Divide,
}

#[derive(Clone, Debug)]
pub struct ScalarCall {
    pub operator: ScalarOperator,
    pub left: u64,
    pub right: u64,
    pub returned_word: Option<u64>,
    pub error: Option<RnError>,
}

#[derive(Clone, Debug)]
pub struct CurrentVector {
    pub kind: CallKind,
    pub label: &'static str,
    pub tick: u8,
    pub output_index: usize,
    pub inner_index: usize,
    pub values: Vec<u64>,
    /// At most17 words: two 1-r returns or eight lanes plus nine merge returns.
    pub scratch: Vec<u64>,
    pub accumulator: Option<u64>,
    pub last_product: Option<u64>,
    pub scalar: Option<ScalarCall>,
    pub complete_words_available: bool,
}

#[derive(Clone, Debug)]
pub struct ReturnedStage {
    pub kind: CallKind,
    pub label: &'static str,
    pub tick: u8,
    pub words: Vec<u64>,
}

#[derive(Clone, Debug)]
pub struct AssembledWord {
    pub index: usize,
    pub component: &'static str,
    pub component_index: usize,
    pub word: u64,
}

/// Read-only view of a caller-owned prefix. This is bounded retained memory,
/// not an fsync journal and not a process-failure/owner qualification.
#[derive(Clone, Debug, Default)]
pub struct Trace85 {
    pub started: bool,
    pub completed: bool,
    pub rejected_reentry: bool,
    pub phase: &'static str,
    pub failed_phase: Option<&'static str>,
    pub semantics: Option<&'static str>,
    pub sources_role: Option<&'static str>,
    pub input: Option<InputSnapshot85>,
    pub refused_homogeneous: Option<RefusedHomogeneousWords>,
    pub mask_words: Option<[[u64; 3]; 33]>,
    pub mask_predicates_returned: u64,
    pub emission_row_predicates_returned: u64,
    pub history_index: [Option<usize>; 7],
    pub history_index_complete: bool,
    pub calls: [CallCensus; CALL_KINDS],
    pub current: Option<CurrentVector>,
    pub pending_return: Option<ReturnedStage>,
    pub returned: Vec<ReturnedStage>,
    pub filtered_mass_words: Option<[u64; 33]>,
    pub public_words: Option<[u64; 43]>,
    pub bank_words: Option<[u64; 9]>,
    pub public_prefix: FeaturePrefix,
    pub horizons: Option<[u8; 3]>,
    pub forecasts: [Option<[u64; 3]>; 7],
    pub assembled: Vec<AssembledWord>,
    pub candidate85_words: Option<[u64; 85]>,
    pub scalar_before: Option<ScalarSnapshot>,
    pub scalar_after: Option<ScalarSnapshot>,
    pub scalar_last_from_this_call: Option<LastOperation>,
    pub error: Option<Error>,
}

/// Private mutable state prevents an outside caller from installing component
/// arrays or replacing the recorded original prefix. Reentry preserves it.
#[derive(Clone, Debug, Default)]
pub struct Prefix85 {
    trace: Trace85,
}
impl Prefix85 {
    pub fn trace(&self) -> &Trace85 {
        &self.trace
    }
}

fn increment(counter: &mut u64) -> Result<()> {
    *counter = counter.checked_add(1).ok_or(Error::CounterOverflow)?;
    Ok(())
}
fn current(trace: &mut Trace85) -> Result<&mut CurrentVector> {
    trace
        .current
        .as_mut()
        .ok_or(Error::Source("MISSING_CURRENT_VECTOR"))
}
fn begin(trace: &mut Trace85, kind: CallKind, label: &'static str, tick: u8) -> Result<()> {
    if trace.pending_return.is_some() {
        return Err(Error::Source("UNCONSUMED_RETURN_PREFIX"));
    }
    trace.phase = label;
    trace.current = Some(CurrentVector {
        kind,
        label,
        tick,
        output_index: 0,
        inner_index: 0,
        values: Vec::new(),
        scratch: Vec::new(),
        accumulator: None,
        last_product: None,
        scalar: None,
        complete_words_available: false,
    });
    increment(&mut trace.calls[kind as usize].attempted)
}
fn finish(trace: &mut Trace85, words: &[u64]) -> Result<()> {
    let cur = current(trace)?;
    // Preserve the full computed vector and pending return BEFORE its gates.
    cur.values = words.to_vec();
    cur.complete_words_available = true;
    let stage = ReturnedStage {
        kind: cur.kind,
        label: cur.label,
        tick: cur.tick,
        words: words.to_vec(),
    };
    let kind = stage.kind;
    trace.pending_return = Some(stage.clone());
    increment(&mut trace.calls[kind as usize].computed)?;
    if words.len() > MAX_STAGE_WORDS || trace.returned.len() >= MAX_RETURNED_STAGES {
        return Err(Error::PrefixCap);
    }
    for word in words {
        rn::finite(*word)?;
    }
    trace.returned.push(stage);
    increment(&mut trace.calls[kind as usize].returned)?;
    trace.pending_return = None;
    Ok(())
}
fn scalar(
    trace: &mut Trace85,
    op: ScalarOperator,
    left: u64,
    right: u64,
    work: &mut Work,
) -> Result<u64> {
    current(trace)?.scalar = Some(ScalarCall {
        operator: op,
        left,
        right,
        returned_word: None,
        error: None,
    });
    let result = match op {
        ScalarOperator::Add => rn::add(left, right, work),
        ScalarOperator::Subtract => rn::subtract(left, right, work),
        ScalarOperator::Multiply => rn::multiply(left, right, work),
        ScalarOperator::Divide => rn::divide(left, right, work),
    };
    let call = current(trace)?
        .scalar
        .as_mut()
        .ok_or(Error::Source("MISSING_SCALAR_PREFIX"))?;
    match result {
        Ok(word) => {
            call.returned_word = Some(word);
            Ok(word)
        }
        Err(error) => {
            call.error = Some(error.clone());
            Err(Error::RN(error))
        }
    }
}
fn append_scratch(trace: &mut Trace85, word: u64) -> Result<()> {
    // Returned word is already present in current.scalar on any cap refusal.
    let cur = current(trace)?;
    if cur.scratch.len() >= 17 {
        return Err(Error::PrefixCap);
    }
    cur.scratch.push(word);
    Ok(())
}
fn positive(word: u64) -> Result<bool> {
    Ok(rn::numeric_key(word)? > SIGN)
}

fn original_prior85(law: &LawCapsule33, work: &mut Work, trace: &mut Trace85) -> Result<[u64; 33]> {
    begin(trace, CallKind::Prior, "SOURCE_PRIOR_FIRST", 0)?;
    // Unique zero-distance argmins on the source31 grid; no offset is added.
    let (plus, minus) = match law.prior_distance_word() {
        0x3fc0_0000_0000_0000 => (17, 13),
        0x3fd8_0000_0000_0000 => (21, 9),
        0x3fe8_0000_0000_0000 => (27, 3),
        _ => return Err(Error::Source("SOURCE_PRIOR_WIDTH")),
    };
    let mut mass = [0; 33];
    current(trace)?.values = mass.to_vec();
    current(trace)?.output_index = plus;
    mass[plus] = scalar(trace, ScalarOperator::Add, mass[plus], HALF, work)?;
    current(trace)?.values = mass.to_vec();
    current(trace)?.output_index = minus;
    mass[minus] = scalar(trace, ScalarOperator::Add, mass[minus], HALF, work)?;
    current(trace)?.values = mass.to_vec();
    finish(trace, &mass)?;
    Ok(mass)
}

fn transition85(
    law: &LawCapsule33,
    slot_index: u8,
    mass: &[u64; 33],
    future: bool,
    work: &mut Work,
    trace: &mut Trace85,
) -> Result<[u64; 33]> {
    let kind = if future {
        CallKind::FutureTransition
    } else {
        CallKind::PastTransition
    };
    begin(
        trace,
        kind,
        if future {
            "SOURCE_FUTURE_MATMUL"
        } else {
            "SOURCE_PAST_MATMUL"
        },
        slot_index,
    )?;
    let slot = law
        .slots()
        .get(slot_index as usize)
        .ok_or(Error::Source("SIX_SLOT_INDEX"))?;
    let mut output = [0; 33];
    // Declared literal branch: each column starts at+0;33 separate products/adds.
    // This is NOT a certification of an installed NumPy @/BLAS reduction.
    for j in 0..33 {
        current(trace)?.output_index = j;
        let mut accumulator = 0;
        current(trace)?.accumulator = Some(accumulator);
        for i in 0..33 {
            current(trace)?.inner_index = i;
            let product = scalar(
                trace,
                ScalarOperator::Multiply,
                mass[i],
                slot.transition_row_major_words[i * 33 + j],
                work,
            )?;
            current(trace)?.last_product = Some(product);
            accumulator = scalar(trace, ScalarOperator::Add, accumulator, product, work)?;
            current(trace)?.accumulator = Some(accumulator);
        }
        output[j] = accumulator;
        current(trace)?.values.push(accumulator);
    }
    finish(trace, &output)?;
    Ok(output)
}

/// Called only after the corresponding transition and only when successful
/// history contains this due tick. Reliability comes from that exact record.
fn lazy_emission85(
    law: &LawCapsule33,
    due: u8,
    reliability: u64,
    work: &mut Work,
    trace: &mut Trace85,
) -> Result<[[u64; 2]; 33]> {
    begin(
        trace,
        CallKind::EmissionNoise,
        "SOURCE_LAZY_NOISE_ARRAY",
        due,
    )?;
    let first = scalar(trace, ScalarOperator::Subtract, ONE, reliability, work)?;
    append_scratch(trace, first)?;
    let second = scalar(trace, ScalarOperator::Subtract, ONE, reliability, work)?;
    append_scratch(trace, second)?;
    let noise = [[reliability, first], [second, reliability]];
    finish(trace, &[reliability, first, second, reliability])?;

    begin(
        trace,
        CallKind::EmissionPair,
        "SOURCE_LAZY_EMISSION_2X2",
        due,
    )?;
    let mut pair = [[0; 2]; 2];
    for row in 0..2 {
        for col in 0..2 {
            current(trace)?.output_index = 2 * row + col;
            current(trace)?.inner_index = 0;
            let a = scalar(
                trace,
                ScalarOperator::Multiply,
                noise[row][0],
                law.confusion()[col],
                work,
            )?;
            current(trace)?.accumulator = Some(a);
            current(trace)?.inner_index = 1;
            let b = scalar(
                trace,
                ScalarOperator::Multiply,
                noise[row][1],
                law.confusion()[2 + col],
                work,
            )?;
            current(trace)?.last_product = Some(b);
            let value = scalar(trace, ScalarOperator::Add, a, b, work)?;
            pair[row][col] = value;
            current(trace)?.values.push(value);
        }
    }
    finish(trace, &[pair[0][0], pair[0][1], pair[1][0], pair[1][1]])?;

    begin(
        trace,
        CallKind::EmissionSelection,
        "SOURCE_COORDINATES_GT_ZERO_SELECT",
        due,
    )?;
    let mut selected = [[0; 2]; 33];
    for i in 0..33 {
        current(trace)?.output_index = i;
        selected[i] = pair[usize::from(positive(law.coordinates()[i])?)];
        current(trace)?.values.extend_from_slice(&selected[i]);
        increment(&mut trace.emission_row_predicates_returned)?;
    }
    let returned = current(trace)?.values.clone();
    finish(trace, &returned)?;
    Ok(selected)
}

fn probability_sum33(
    values: &[u64; 33],
    due: u8,
    work: &mut Work,
    trace: &mut Trace85,
) -> Result<u64> {
    begin(
        trace,
        CallKind::Normalizer,
        "SOURCE_ONE_CONTIGUOUS_SUM33",
        due,
    )?;
    for word in values {
        rn::nonnegative(*word)?;
    }
    let mut lanes = [0; 8];
    lanes.copy_from_slice(&values[..8]);
    current(trace)?.scratch = lanes.to_vec();
    for chunk in 0..3 {
        for lane in 0..8 {
            current(trace)?.output_index = lane;
            current(trace)?.inner_index = 8 + 8 * chunk + lane;
            lanes[lane] = scalar(
                trace,
                ScalarOperator::Add,
                lanes[lane],
                values[8 + 8 * chunk + lane],
                work,
            )?;
            current(trace)?.scratch[lane] = lanes[lane];
        }
    }
    // This exact return order is part of the new reference's failure prefix.
    let a = scalar(trace, ScalarOperator::Add, lanes[0], lanes[1], work)?;
    append_scratch(trace, a)?;
    let b = scalar(trace, ScalarOperator::Add, lanes[2], lanes[3], work)?;
    append_scratch(trace, b)?;
    let c = scalar(trace, ScalarOperator::Add, lanes[4], lanes[5], work)?;
    append_scratch(trace, c)?;
    let d = scalar(trace, ScalarOperator::Add, lanes[6], lanes[7], work)?;
    append_scratch(trace, d)?;
    let ab = scalar(trace, ScalarOperator::Add, a, b, work)?;
    append_scratch(trace, ab)?;
    let cd = scalar(trace, ScalarOperator::Add, c, d, work)?;
    append_scratch(trace, cd)?;
    let merged = scalar(trace, ScalarOperator::Add, ab, cd, work)?;
    append_scratch(trace, merged)?;
    let tail = scalar(trace, ScalarOperator::Add, merged, values[32], work)?;
    append_scratch(trace, tail)?;
    let result = scalar(trace, ScalarOperator::Add, 0, tail, work)?;
    append_scratch(trace, result)?;
    finish(trace, &[result])?;
    Ok(result)
}

#[derive(Debug)]
struct SourceFilter85<'a> {
    law: &'a LawCapsule33,
    mass: [u64; 33],
    tick: u8,
}

fn source_filter85<'a>(
    law: &'a LawCapsule33,
    work: &mut Work,
    trace: &mut Trace85,
) -> Result<SourceFilter85<'a>> {
    let mut mass = original_prior85(law, work, trace)?;
    // Original represent creates its history dictionary AFTER prior_mass.
    trace.phase = "SOURCE_HISTORY_INDEX_AFTER_PRIOR";
    for (ordinal, observation) in law.controller().history.iter().enumerate() {
        let due = observation.observation_tick as usize;
        if due == 0
            || due > law.controller().tick as usize
            || due > 6
            || trace.history_index[due].is_some()
        {
            return Err(Error::Source("SOURCE_HISTORY_INDEX"));
        }
        trace.history_index[due] = Some(ordinal);
    }
    trace.history_index_complete = true;
    for tick in 0..law.controller().tick {
        mass = transition85(law, tick, &mass, false, work, trace)?;
        if let Some(ordinal) = trace.history_index[(tick + 1) as usize] {
            let observation = law
                .controller()
                .history
                .get(ordinal)
                .ok_or(Error::Source("SOURCE_OBSERVATION_ORDINAL"))?;
            if observation.value > 1 {
                return Err(Error::Source("SOURCE_OBSERVATION_VALUE"));
            }
            let selected =
                lazy_emission85(law, tick + 1, observation.reliability_word, work, trace)?;
            begin(
                trace,
                CallKind::ObservationProduct,
                "SOURCE_OBSERVATION_INPLACE_PRODUCT",
                tick + 1,
            )?;
            for i in 0..33 {
                current(trace)?.output_index = i;
                mass[i] = scalar(
                    trace,
                    ScalarOperator::Multiply,
                    mass[i],
                    selected[i][observation.value as usize],
                    work,
                )?;
                current(trace)?.values.push(mass[i]);
            }
            finish(trace, &mass)?;
            let denominator = probability_sum33(&mass, tick + 1, work, trace)?;
            trace.phase = "SOURCE_FINITE_POSITIVE_NORMALIZER_ADMISSION";
            // No second sum, tolerance, replacement denominator or renormalize.
            // Zero/impossible observation is a typed refusal, not NumPy NaN.
            if !positive(denominator)? {
                return Err(Error::Source("IMPOSSIBLE_OBSERVATION_NORMALIZER"));
            }
            begin(
                trace,
                CallKind::Normalization,
                "SOURCE_ONE_VECTOR_DIVISION",
                tick + 1,
            )?;
            for i in 0..33 {
                current(trace)?.output_index = i;
                mass[i] = scalar(trace, ScalarOperator::Divide, mass[i], denominator, work)?;
                current(trace)?.values.push(mass[i]);
            }
            finish(trace, &mass)?;
        }
    }
    begin(
        trace,
        CallKind::FilteredMass,
        "SOURCE_FILTERED_MASS_RETURN",
        law.controller().tick,
    )?;
    trace.filtered_mass_words = Some(mass);
    finish(trace, &mass)?;
    Ok(SourceFilter85 {
        law,
        mass,
        tick: law.controller().tick,
    })
}

fn mask_forecast85(
    mask: &[[u64; 3]; 33],
    mass: &[u64; 33],
    tick: u8,
    work: &mut Work,
    trace: &mut Trace85,
) -> Result<[u64; 3]> {
    begin(
        trace,
        CallKind::MaskForecast,
        "SOURCE_LEARNED_FULL33_MASK_MATMUL",
        tick,
    )?;
    let mut output = [0; 3];
    for j in 0..3 {
        current(trace)?.output_index = j;
        let mut accumulator = 0;
        current(trace)?.accumulator = Some(accumulator);
        for i in 0..33 {
            current(trace)?.inner_index = i;
            let product = scalar(trace, ScalarOperator::Multiply, mass[i], mask[i][j], work)?;
            current(trace)?.last_product = Some(product);
            accumulator = scalar(trace, ScalarOperator::Add, accumulator, product, work)?;
            current(trace)?.accumulator = Some(accumulator);
        }
        output[j] = accumulator;
        current(trace)?.values.push(accumulator);
    }
    finish(trace, &output)?;
    Ok(output)
}

fn learned_bank85(
    filtered: &SourceFilter85<'_>,
    mask: &[[u64; 3]; 33],
    work: &mut Work,
    trace: &mut Trace85,
) -> Result<[u64; 9]> {
    let t = filtered.tick;
    let horizons = [(t + 1).min(6), (t + 2).min(6), 6];
    trace.horizons = Some(horizons);
    let mut future = filtered.mass;
    // Source computes this even if no requested horizon equals the current tick.
    let initial = mask_forecast85(mask, &future, t, work, trace)?;
    trace.forecasts[t as usize] = Some(initial);
    for tick in t..6 {
        future = transition85(filtered.law, tick, &future, true, work, trace)?;
        if horizons.contains(&(tick + 1)) {
            let result = mask_forecast85(mask, &future, tick + 1, work, trace)?;
            trace.forecasts[(tick + 1) as usize] = Some(result);
        }
    }
    begin(
        trace,
        CallKind::LearnedBank,
        "SOURCE_BANK_CONCAT_DUPLICATE_HORIZONS",
        t,
    )?;
    let mut bank = [0; 9];
    for h in 0..3 {
        let result = trace.forecasts[horizons[h] as usize]
            .ok_or(Error::Source("SOURCE_MISSING_FORECAST"))?;
        for j in 0..3 {
            let index = 3 * h + j;
            bank[index] = result[j];
            current(trace)?.output_index = index;
            current(trace)?.values.push(result[j]);
        }
    }
    trace.bank_words = Some(bank);
    finish(trace, &bank)?;
    Ok(bank)
}

#[derive(Debug)]
pub struct Represent85<'a> {
    law: &'a LawCapsule33,
    public: [u64; 43],
    mass: [u64; 33],
    bank: [u64; 9],
    words: [u64; DIMENSIONS],
}
impl<'a> Represent85<'a> {
    pub fn words(&self) -> &[u64; DIMENSIONS] {
        &self.words
    }
    /// Original represent's return tuple, distinct from predict's85 concat.
    pub fn represent_tuple(&self) -> (&[u64; 33], &[u64; 9], &[u64; 43]) {
        (&self.mass, &self.bank, &self.public)
    }
    pub fn originating_law(&self) -> &'a LawCapsule33 {
        self.law
    }
    pub fn sources(&self) -> &SourcePins {
        self.law.sources()
    }
    pub fn semantics(&self) -> &'static str {
        SEMANTICS
    }
    pub fn installed_numpy_or_blas_qualification(&self) -> bool {
        false
    }
    pub fn original_input_authentication_authority(&self) -> bool {
        false
    }
    pub fn derived_state_reachability_authority(&self) -> bool {
        false
    }
    pub fn homogeneous_equivalence_authority(&self) -> bool {
        false
    }
    pub fn neural_or_quality_authority(&self) -> bool {
        false
    }
}

fn success_census(law: &LawCapsule33, work: &Work, trace: &mut Trace85) -> Result<()> {
    trace.phase = "COMPLETE85_LITERAL_CENSUS";
    let t = u64::from(law.controller().tick);
    let k = law.controller().history.len() as u64;
    let pending = u64::from(law.controller().pending.is_some());
    let forecasts = match t {
        0..=3 => 4,
        4 => 3,
        5 => 2,
        6 => 1,
        _ => return Err(Error::Source("TICK")),
    };
    let expected = [
        (CallKind::Prior, 1),
        (CallKind::PastTransition, t),
        (CallKind::EmissionNoise, k),
        (CallKind::EmissionPair, k),
        (CallKind::EmissionSelection, k),
        (CallKind::ObservationProduct, k),
        (CallKind::Normalizer, k),
        (CallKind::Normalization, k),
        (CallKind::FilteredMass, 1),
        (CallKind::Public43, 1),
        (CallKind::FutureTransition, 6 - t),
        (CallKind::MaskForecast, forecasts),
        (CallKind::LearnedBank, 1),
        (CallKind::Assembly, 1),
    ];
    for (kind, count) in expected {
        if trace.calls[kind as usize]
            != (CallCensus {
                attempted: count,
                computed: count,
                returned: count,
            })
        {
            return Err(Error::Source("HIGH_LEVEL_CALL_CENSUS"));
        }
    }
    let expected_scalar = 13_085 + 113 * k + 198 * forecasts + pending;
    let before = trace
        .scalar_before
        .as_ref()
        .ok_or(Error::Source("MISSING_SCALAR_START"))?;
    let attempted = work
        .attempted
        .checked_sub(before.attempted)
        .ok_or(Error::CounterOverflow)?;
    let returned = work
        .returned
        .checked_sub(before.returned)
        .ok_or(Error::CounterOverflow)?;
    if expected_scalar > MAX_SUCCESSFUL_LITERAL_CALLS
        || attempted != expected_scalar
        || returned != expected_scalar
        || trace.mask_predicates_returned != 99
        || trace.emission_row_predicates_returned != 33 * k
        || trace.assembled.len() != DIMENSIONS
    {
        return Err(Error::Source("LITERAL_OR_WORD_CENSUS"));
    }
    Ok(())
}

fn run_source85<'a>(
    law: &'a LawCapsule33,
    work: &mut Work,
    trace: &mut Trace85,
) -> Result<Represent85<'a>> {
    trace.phase = "SOURCE_BOUNDED_INPUT_SNAPSHOT";
    if law.slots().len() != 6 || law.controller().history.len() > 3 || law.controller().tick > 6 {
        return Err(Error::Source("SOURCE_INPUT_SHAPE_CAP"));
    }
    trace.sources_role = Some("root provenance anchors; not a digest of a derived controller");
    trace.input = Some(InputSnapshot85 {
        sources: law.sources().clone(),
        coordinates_words: *law.coordinates(),
        confusion_row_major_words: *law.confusion(),
        slots: law.slots().to_vec(),
        prior_distance_word: law.prior_distance_word(),
        latency_word: law.latency_word(),
        repair_word: law.repair_word(),
        failure_word: law.failure_word(),
        controller: law.controller().clone(),
    });
    trace.phase = "SOURCE_CONSTRUCTOR_GRID_AND_MASK_ADMISSION";
    crate::source_interface::require_original_grid(law).map_err(Error::Grid)?;
    // The policy constructor's mask is public model metadata; not a future
    // observation. These99 finite-word comparisons are not RN arithmetic calls.
    let thresholds = [SIGN | HALF, 0, HALF];
    let mut mask = [[0; 3]; 33];
    trace.mask_words = Some(mask);
    for i in 0..33 {
        for j in 0..3 {
            mask[i][j] = if rn::numeric_key(law.coordinates()[i])? > rn::numeric_key(thresholds[j])?
            {
                ONE
            } else {
                0
            };
            trace.mask_words = Some(mask);
            increment(&mut trace.mask_predicates_returned)?;
        }
    }

    let filtered = source_filter85(law, work, trace)?;
    // Original represent invokes public_features after the filter and BEFORE
    // the learned bank. No teacher branch or caller-supplied bank is admitted.
    begin(
        trace,
        CallKind::Public43,
        "SOURCE_PUBLIC43_AFTER_FILTER",
        filtered.tick,
    )?;
    let public = public43::public_features43(law, work, &mut trace.public_prefix)
        .map_err(Error::Public43)?;
    let public_words = *public.words();
    trace.public_words = Some(public_words);
    current(trace)?.values = public_words.to_vec();
    current(trace)?.complete_words_available = true;
    if !core::ptr::eq(public.originating_law(), law) {
        return Err(Error::Source("SAME_IMMUTABLE_LAW_BORROW"));
    }
    finish(trace, &public_words)?;

    let bank = learned_bank85(&filtered, &mask, work, trace)?;
    begin(
        trace,
        CallKind::Assembly,
        "PREDICT_CONCAT_PUBLIC43_MASS33_BANK9",
        filtered.tick,
    )?;
    let mut words = [0; DIMENSIONS];
    for i in 0..DIMENSIONS {
        let (component, component_index, word) = if i < 43 {
            ("public43", i, public_words[i])
        } else if i < 76 {
            ("deployment_mass33", i - 43, filtered.mass[i - 43])
        } else {
            ("learned_bank9", i - 76, bank[i - 76])
        };
        words[i] = word;
        current(trace)?.output_index = i;
        current(trace)?.values.push(word);
        // Preserve each returned word before any final count/finite gate.
        trace.assembled.push(AssembledWord {
            index: i,
            component,
            component_index,
            word,
        });
        rn::finite(word)?;
    }
    trace.candidate85_words = Some(words);
    finish(trace, &words)?;
    success_census(law, work, trace)?;
    Ok(Represent85 {
        law,
        public: public_words,
        mass: filtered.mass,
        bank,
        words,
    })
}

/// One new source-interface invocation. Work is cumulative and never reset.
/// The prefix retains its original failure or success on rejected reentry.
/// Allocation aborts, panics and external process failure require an owner;
// this source-only library does not claim a crash-safe or elapsed-time bound.
pub fn represent85<'a>(
    input: Input85<'a>,
    work: &mut Work,
    prefix: &mut Prefix85,
) -> Result<Represent85<'a>> {
    if prefix.trace.started {
        prefix.trace.rejected_reentry = true;
        return Err(Error::PrefixReused);
    }
    let trace = &mut prefix.trace;
    trace.started = true;
    trace.phase = "BEGIN_NEW_SOURCE_INTERFACE";
    trace.semantics = Some(SEMANTICS);
    trace.scalar_before = Some(ScalarSnapshot::capture(work));
    let initial_attempted = work.attempted;
    let result = match input {
        Input85::SourceLaw(law) => run_source85(law, work, trace),
        Input85::HomogeneousChart(chart) => {
            let (mass_words, b_word) = chart.words();
            trace.phase = "REFUSE_HOMOGENEOUS_AS_NORMALIZED_DEPLOYMENT_MASS";
            trace.refused_homogeneous = Some(RefusedHomogeneousWords {
                mass_words: *mass_words,
                independent_b_word: b_word,
            });
            Err(Error::HomogeneousTargetIsNotDeploymentBelief)
        }
    };
    trace.scalar_after = Some(ScalarSnapshot::capture(work));
    if work.attempted > initial_attempted {
        trace.scalar_last_from_this_call = work.last.clone();
    }
    match &result {
        Ok(_) => {
            trace.completed = true;
            trace.phase = "RETURNED_ALL85_SOURCE_REFERENCE";
        }
        Err(error) => {
            trace.failed_phase = Some(trace.phase);
            trace.phase = "FAILED_WITH_RETURNED_PREFIX";
            trace.error = Some(error.clone());
        }
    }
    result
}

pub fn source_only_not_compiled_or_qualified() -> bool {
    true
}
pub fn original_table_stochasticity_or_tolerance_certified() -> bool {
    false
}
