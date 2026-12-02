//! DRAFT: the exact 43 public features consumed by NumpyPolicy.represent.
//! Source words and typed public state only; no host floating arithmetic,
//! mass/bank, teacher, hidden truth, model inference, files, or execution owner.
//! Requires the separately drafted latency_word/repair_word read-only getters.
use crate::law_adapter::Controller;
use crate::law_adapter::LawCapsule33;
use crate::law_adapter::SourcePins;
use crate::literal64::Error as RnError;
use crate::literal64::LastOperation;
use crate::literal64::Work;
use crate::literal64::HALF;
use crate::literal64::ONE;
use crate::literal64::SIGN;
use crate::literal64::{self as rn};

pub const DIMENSIONS: usize = 43;
const TWO: u64 = 0x4000_0000_0000_0000;
const THREE: u64 = 0x4008_0000_0000_0000;
const SIX: u64 = 0x4018_0000_0000_0000;
const NINE: u64 = 0x4022_0000_0000_0000;
type Result<T> = core::result::Result<T, Error>;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Error {
    RN(RnError),
    Source(&'static str),
    PrefixReused,
    CounterOverflow,
}
impl From<RnError> for Error {
    fn from(error: RnError) -> Self {
        Self::RN(error)
    }
}

/// Exact declared public slot fields. Transition tables are intentionally absent.
#[derive(Clone, Debug)]
pub struct PublicSlot {
    pub duration_word: u64,
    pub drive: i8,
    pub reliability_word: u64,
    pub read_price_word: u64,
    pub read_delay: u8,
}

/// Complete public controller, including stored elapsed/charges and history.
/// Nothing is reconstructed from tick; no original world/packet file is opened.
#[derive(Clone, Debug)]
pub struct InputSnapshot {
    pub sources: SourcePins,
    pub controller: Controller,
    pub slots: Vec<PublicSlot>,
    pub latency_word: u64,
    pub repair_word: u64,
    pub failure_word: u64,
    pub prior_distance_word: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Recipe {
    CopyWord,
    ExactInteger,
    ExactBoolean,
    Divide,
}

#[derive(Clone, Debug)]
pub struct FeatureRecord {
    pub index: usize,
    pub source: &'static str,
    pub slot: Option<u8>,
    pub recipe: Recipe,
    pub operands: [u64; 2],
    pub operand_count: u8,
    pub returned_word: Option<u64>,
    pub error: Option<Error>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ScalarCounts {
    pub attempted: u64,
    pub returned: u64,
    pub bit_visits_attempted: u64,
    pub bit_visits_admitted: u64,
    pub integer_ratio_steps: u64,
}
impl ScalarCounts {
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

/// A single invocation owns this caller-retained prefix. Reuse refuses without
/// clearing the original result/error. This is bounded memory, not durable I/O.
#[derive(Clone, Debug, Default)]
pub struct FeaturePrefix {
    pub started: bool,
    pub completed: bool,
    pub rejected_reentry: bool,
    pub phase: &'static str,
    pub failed_phase: Option<&'static str>,
    pub source_pins: Option<SourcePins>,
    pub input_slot_count: usize,
    pub input_history_count: usize,
    pub inputs: Option<InputSnapshot>,
    pub feature_attempts: u64,
    pub feature_returns: u64,
    pub current: Option<FeatureRecord>,
    pub returned: Vec<FeatureRecord>,
    pub scalar_before: Option<ScalarCounts>,
    pub scalar_after: Option<ScalarCounts>,
    pub scalar_last_from_this_call: Option<LastOperation>,
    pub error: Option<Error>,
}
impl FeaturePrefix {
    fn begin_feature(
        &mut self,
        index: usize,
        source: &'static str,
        slot: Option<u8>,
        recipe: Recipe,
        operands: [u64; 2],
        operand_count: u8,
    ) -> Result<()> {
        self.phase = "FEATURE_ATTEMPT";
        self.current = Some(FeatureRecord {
            index,
            source,
            slot,
            recipe,
            operands,
            operand_count,
            returned_word: None,
            error: None,
        });
        self.feature_attempts = self
            .feature_attempts
            .checked_add(1)
            .ok_or(Error::CounterOverflow)?;
        if index >= DIMENSIONS || index != self.returned.len() {
            return Err(Error::Source("FEATURE_ORDER_OR_CAP"));
        }
        Ok(())
    }

    fn finish_feature(&mut self, result: Result<u64>) -> Result<u64> {
        let word = match result {
            Ok(word) => {
                // Preserve a returned word before finite/count/final gates.
                if let Some(record) = &mut self.current {
                    record.returned_word = Some(word);
                }
                word
            }
            Err(error) => {
                if let Some(record) = &mut self.current {
                    record.error = Some(error.clone());
                }
                return Err(error);
            }
        };
        if let Err(error) = rn::finite(word) {
            let error = Error::RN(error);
            if let Some(record) = &mut self.current {
                record.error = Some(error.clone());
            }
            return Err(error);
        }
        let count = self
            .feature_returns
            .checked_add(1)
            .ok_or(Error::CounterOverflow)?;
        let record = self
            .current
            .as_ref()
            .ok_or(Error::Source("MISSING_CURRENT_FEATURE"))?
            .clone();
        if self.returned.len() >= DIMENSIONS {
            return Err(Error::Source("FEATURE_PREFIX_CAP"));
        }
        self.returned.push(record);
        self.feature_returns = count;
        self.phase = "FEATURE_RETURNED";
        Ok(word)
    }

    fn copy(
        &mut self,
        index: usize,
        source: &'static str,
        slot: Option<u8>,
        recipe: Recipe,
        word: u64,
    ) -> Result<u64> {
        self.begin_feature(index, source, slot, recipe, [word, 0], 1)?;
        self.finish_feature(Ok(word))
    }

    fn divide(
        &mut self,
        index: usize,
        source: &'static str,
        slot: Option<u8>,
        numerator: u64,
        denominator: u64,
        work: &mut Work,
    ) -> Result<u64> {
        self.begin_feature(
            index,
            source,
            slot,
            Recipe::Divide,
            [numerator, denominator],
            2,
        )?;
        let result = rn::divide(numerator, denominator, work).map_err(Error::RN);
        self.finish_feature(result)
    }
}

fn unsigned_word(value: u8) -> Result<u64> {
    // Small Python integers are exactly representable. No float conversion.
    Ok(match value {
        0 => 0,
        1 => ONE,
        2 => TWO,
        3 => THREE,
        4 => 0x4010_0000_0000_0000,
        5 => 0x4014_0000_0000_0000,
        6 => SIX,
        _ => return Err(Error::Source("SMALL_INTEGER_RANGE")),
    })
}
fn signed_unit_word(value: i8) -> Result<u64> {
    Ok(match value {
        -1 => SIGN | ONE,
        0 => 0,
        1 => ONE,
        _ => return Err(Error::Source("SIGNED_UNIT_RANGE")),
    })
}
fn boolean_word(value: bool) -> u64 {
    if value {
        ONE
    } else {
        0
    }
}
fn bounded(word: u64, lower: u64, upper: Option<u64>, strict_lower: bool) -> Result<()> {
    let key = rn::numeric_key(word)?;
    let low = rn::numeric_key(lower)?;
    if key < low || (strict_lower && key == low) {
        return Err(Error::Source("PUBLIC_WORD_LOWER_RANGE"));
    }
    if let Some(high) = upper {
        if key > rn::numeric_key(high)? {
            return Err(Error::Source("PUBLIC_WORD_UPPER_RANGE"));
        }
    }
    Ok(())
}

/// Validate the public-only subset without correcting or recomputing it.
/// These are value-domain/causality checks, not full action-path reachability.
fn admit(input: &InputSnapshot) -> Result<()> {
    let c = &input.controller;
    if input.slots.len() != 6 || c.tick > 6 || c.budget > 3 || c.history.len() > 3 {
        return Err(Error::Source("PUBLIC_SHAPE"));
    }
    bounded(c.elapsed_word, 0, None, false)?;
    bounded(c.charges_word, 0, None, false)?;
    bounded(c.last_reliability_word, HALF, Some(ONE), false)?;
    signed_unit_word(c.last_symbol)?;
    bounded(input.latency_word, 0, None, false)?;
    bounded(input.repair_word, 0, None, false)?;
    bounded(input.failure_word, 0, Some(ONE), false)?;
    if ![
        0x3fc0_0000_0000_0000,
        0x3fd8_0000_0000_0000,
        0x3fe8_0000_0000_0000,
    ]
    .contains(&input.prior_distance_word)
    {
        return Err(Error::Source("ORIGINAL_PRIOR_WIDTH"));
    }
    for slot in &input.slots {
        bounded(slot.duration_word, 0, Some(TWO), true)?;
        signed_unit_word(slot.drive)?;
        bounded(slot.reliability_word, HALF, Some(ONE), false)?;
        bounded(slot.read_price_word, 0, None, false)?;
        if !(1..=2).contains(&slot.read_delay) {
            return Err(Error::Source("READ_DELAY"));
        }
    }
    if (!c.terminal && c.submitted.is_some())
        || c.submitted.is_some_and(|value| value > 1)
        || (c.terminal && c.pending.is_some())
    {
        return Err(Error::Source("TERMINAL_PUBLIC_FIELDS"));
    }
    if let Some((source, due)) = c.pending {
        if source >= 6 || !(source < c.tick && c.tick < due && due <= 6) || c.broken {
            return Err(Error::Source("PENDING_PUBLIC_TIMING"));
        }
        let expected_due = source
            .checked_add(input.slots[source as usize].read_delay)
            .ok_or(Error::CounterOverflow)?;
        if expected_due != due {
            return Err(Error::Source("PENDING_PUBLIC_DELAY"));
        }
    }
    let mut previous = 0;
    for observation in &c.history {
        if observation.source_tick >= 6
            || observation.observation_tick <= previous
            || observation.observation_tick > c.tick
            || observation.value > 1
        {
            return Err(Error::Source("PUBLIC_HISTORY_ORDER"));
        }
        let expected_due = observation
            .source_tick
            .checked_add(input.slots[observation.source_tick as usize].read_delay)
            .ok_or(Error::CounterOverflow)?;
        if expected_due != observation.observation_tick {
            return Err(Error::Source("PUBLIC_HISTORY_DELAY"));
        }
        bounded(observation.reliability_word, HALF, Some(ONE), false)?;
        if observation.reliability_word
            != input.slots[(observation.observation_tick - 1) as usize].reliability_word
        {
            return Err(Error::Source("PUBLIC_HISTORY_RELIABILITY"));
        }
        previous = observation.observation_tick;
    }
    let expected_last = c.history.last().map_or((0, HALF), |observation| {
        (
            2 * observation.value as i8 - 1,
            observation.reliability_word,
        )
    });
    if (c.last_symbol, c.last_reliability_word) != expected_last {
        return Err(Error::Source("PUBLIC_LAST_OBSERVATION"));
    }
    Ok(())
}

/// Immutable typed result bound to the original law reference. Private words
/// cannot be replaced through this type. This does not assemble/qualify85 inputs.
#[derive(Debug)]
pub struct PublicFeatures43<'a> {
    law: &'a LawCapsule33,
    words: [u64; DIMENSIONS],
}
impl<'a> PublicFeatures43<'a> {
    pub fn words(&self) -> &[u64; DIMENSIONS] {
        &self.words
    }
    pub fn originating_law(&self) -> &'a LawCapsule33 {
        self.law
    }
    pub fn sources(&self) -> &SourcePins {
        self.law.sources()
    }
    pub fn original_input_or_dispatch_authority(&self) -> bool {
        false
    }
    pub fn full85_feature_qualification(&self) -> bool {
        false
    }
    pub fn state_reachability_certified(&self) -> bool {
        false
    }
}

/// Literal legacy36 followed by the six known exogenous drives and prior width.
/// Success takes exactly15+is_some(pending) DIVIDE operations and43 field writes.
/// Copy/exact integer/bool conversions are not counted as RN arithmetic calls.
/// The supplied Work is never reset; caller retains it even on Err.
pub fn public_features43<'a>(
    law: &'a LawCapsule33,
    work: &mut Work,
    prefix: &mut FeaturePrefix,
) -> Result<PublicFeatures43<'a>> {
    if prefix.started
        || prefix.completed
        || prefix.rejected_reentry
        || !prefix.phase.is_empty()
        || prefix.failed_phase.is_some()
        || prefix.source_pins.is_some()
        || prefix.input_slot_count != 0
        || prefix.input_history_count != 0
        || prefix.inputs.is_some()
        || prefix.feature_attempts != 0
        || prefix.feature_returns != 0
        || prefix.current.is_some()
        || !prefix.returned.is_empty()
        || prefix.scalar_before.is_some()
        || prefix.scalar_after.is_some()
        || prefix.scalar_last_from_this_call.is_some()
        || prefix.error.is_some()
    {
        prefix.rejected_reentry = true;
        return Err(Error::PrefixReused);
    }
    prefix.started = true;
    prefix.phase = "INPUT_SNAPSHOT";
    prefix.source_pins = Some(law.sources().clone());
    prefix.input_slot_count = law.slots().len();
    prefix.input_history_count = law.controller().history.len();
    prefix.scalar_before = Some(ScalarCounts::capture(work));
    let scalar_start_attempted = work.attempted;
    let scalar_start_returned = work.returned;
    let result = (|| -> Result<PublicFeatures43<'a>> {
        if law.slots().len() != 6 || law.controller().history.len() > 3 {
            return Err(Error::Source("INPUT_SNAPSHOT_CAP"));
        }
        let input = InputSnapshot {
            sources: law.sources().clone(),
            controller: law.controller().clone(),
            slots: law
                .slots()
                .iter()
                .map(|slot| PublicSlot {
                    duration_word: slot.duration_word,
                    drive: slot.drive,
                    reliability_word: slot.reliability_word,
                    read_price_word: slot.read_price_word,
                    read_delay: slot.read_delay,
                })
                .collect(),
            latency_word: law.latency_word(),
            repair_word: law.repair_word(),
            failure_word: law.failure_word(),
            prior_distance_word: law.prior_distance_word(),
        };
        // Preserve all bounded public fields before any value/causality gate.
        prefix.inputs = Some(input.clone());
        prefix.phase = "PUBLIC_ADMISSION";
        admit(&input)?;
        let c = &input.controller;
        let mut words = [0; DIMENSIONS];
        words[0] = prefix.divide(0, "state.tick / 6", None, unsigned_word(c.tick)?, SIX, work)?;
        words[1] = prefix.divide(
            1,
            "state.budget / 3",
            None,
            unsigned_word(c.budget)?,
            THREE,
            work,
        )?;
        words[2] = prefix.divide(2, "state.elapsed / 9", None, c.elapsed_word, NINE, work)?;
        words[3] = prefix.copy(3, "state.charges", None, Recipe::CopyWord, c.charges_word)?;
        words[4] = prefix.copy(
            4,
            "float(state.broken)",
            None,
            Recipe::ExactBoolean,
            boolean_word(c.broken),
        )?;
        words[5] = prefix.copy(
            5,
            "float(pending is not None)",
            None,
            Recipe::ExactBoolean,
            boolean_word(c.pending.is_some()),
        )?;
        words[6] = if let Some((_, due)) = c.pending {
            // Python subtracts two exact bounded integers before true division.
            let gap = due
                .checked_sub(c.tick)
                .ok_or(Error::Source("PENDING_GAP"))?;
            prefix.divide(
                6,
                "(pending.due_tick - state.tick) / 2",
                None,
                unsigned_word(gap)?,
                TWO,
                work,
            )?
        } else {
            prefix.copy(6, "absent pending: literal +0.0", None, Recipe::CopyWord, 0)?
        };
        words[7] = prefix.copy(
            7,
            "state.last_symbol",
            None,
            Recipe::ExactInteger,
            signed_unit_word(c.last_symbol)?,
        )?;
        words[8] = prefix.copy(
            8,
            "state.last_reliability",
            None,
            Recipe::CopyWord,
            c.last_reliability_word,
        )?;
        words[9] = prefix.copy(
            9,
            "public.latency_price",
            None,
            Recipe::CopyWord,
            input.latency_word,
        )?;
        words[10] = prefix.copy(
            10,
            "public.repair_price",
            None,
            Recipe::CopyWord,
            input.repair_word,
        )?;
        words[11] = prefix.copy(
            11,
            "public.failure_probability",
            None,
            Recipe::CopyWord,
            input.failure_word,
        )?;
        for i in 0..6 {
            let slot = &input.slots[i];
            let base = 12 + 4 * i;
            let ordinal = Some(i as u8);
            words[base] = prefix.divide(
                base,
                "public.duration[i] / 2",
                ordinal,
                slot.duration_word,
                TWO,
                work,
            )?;
            words[base + 1] = prefix.copy(
                base + 1,
                "public.reliability[i]",
                ordinal,
                Recipe::CopyWord,
                slot.reliability_word,
            )?;
            words[base + 2] = prefix.copy(
                base + 2,
                "public.read_price[i]",
                ordinal,
                Recipe::CopyWord,
                slot.read_price_word,
            )?;
            words[base + 3] = prefix.divide(
                base + 3,
                "public.read_delay[i] / 2",
                ordinal,
                unsigned_word(slot.read_delay)?,
                TWO,
                work,
            )?;
        }
        // joint_task.public_features appends the six public drives in slot order.
        for i in 0..6 {
            words[36 + i] = prefix.copy(
                36 + i,
                "public.drive[i]",
                Some(i as u8),
                Recipe::ExactInteger,
                signed_unit_word(input.slots[i].drive)?,
            )?;
        }
        words[42] = prefix.copy(
            42,
            "public.prior_distance",
            None,
            Recipe::CopyWord,
            input.prior_distance_word,
        )?;
        prefix.phase = "FINAL_FEATURE_COUNT_GATE";
        let expected_divisions = 15 + u64::from(c.pending.is_some());
        let attempts = work
            .attempted
            .checked_sub(scalar_start_attempted)
            .ok_or(Error::CounterOverflow)?;
        let returns = work
            .returned
            .checked_sub(scalar_start_returned)
            .ok_or(Error::CounterOverflow)?;
        if prefix.feature_attempts != 43
            || prefix.feature_returns != 43
            || prefix.returned.len() != 43
            || attempts != expected_divisions
            || returns != expected_divisions
        {
            return Err(Error::Source("FEATURE_OR_LITERAL_OPERATION_CENSUS"));
        }
        Ok(PublicFeatures43 { law, words })
    })();
    prefix.scalar_after = Some(ScalarCounts::capture(work));
    if work.attempted > scalar_start_attempted {
        prefix.scalar_last_from_this_call = work.last.clone();
    }
    match &result {
        Ok(_) => {
            prefix.completed = true;
            prefix.phase = "RETURNED_ALL_43";
        }
        Err(error) => {
            prefix.failed_phase = Some(prefix.phase);
            prefix.phase = "FAILED_WITH_RETAINED_PREFIX";
            prefix.error = Some(error.clone());
            if let Some(record) = &mut prefix.current {
                if record.error.is_none() && record.returned_word.is_none() {
                    record.error = Some(error.clone());
                }
            }
        }
    }
    result
}

pub fn original_numpy_or_native_qualified() -> bool {
    false
}
pub fn model_quality_or_production_authority() -> bool {
    false
}
