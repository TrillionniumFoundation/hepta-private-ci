//! Source-only DRAFT native adapter for a bounded, externally authenticated
//! own-law word capsule. No execution, Bellman compilation or authority exists.
//! No serde, NumPy, truth assets, H, Q labels or floating arithmetic are used.

const SIGN: u64 = 1 << 63;
const ABS: u64 = SIGN - 1;
const EXP: u64 = 0x7ff0_0000_0000_0000;
const ONE: u64 = 0x3ff0_0000_0000_0000;
const HALF: u64 = 0x3fe0_0000_0000_0000;
const TWO: u64 = 0x4000_0000_0000_0000;
type Result<T> = core::result::Result<T, &'static str>;

fn finite(word: u64) -> Result<u64> {
    if word & EXP == EXP {
        Err("NONFINITE_WORD")
    } else {
        Ok(word)
    }
}
fn key(word: u64) -> u64 {
    if word & ABS == 0 {
        SIGN
    } else if word & SIGN != 0 {
        !word
    } else {
        word | SIGN
    }
}
fn nonnegative(word: u64) -> Result<u64> {
    finite(word)?;
    if key(word) < SIGN {
        Err("NEGATIVE_COEFFICIENT")
    } else {
        Ok(word)
    }
}
fn between(word: u64, lo: u64, hi: u64) -> Result<u64> {
    finite(word)?;
    if key(word) < key(lo) || key(word) > key(hi) {
        Err("SCALAR_RANGE")
    } else {
        Ok(word)
    }
}

struct Reader<'a> {
    data: &'a [u8],
    cursor: usize,
}
impl<'a> Reader<'a> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N]> {
        let end = self.cursor.checked_add(N).ok_or("SIZE_OVERFLOW")?;
        let bytes = self.data.get(self.cursor..end).ok_or("TRUNCATED")?;
        let mut output = [0; N];
        output.copy_from_slice(bytes);
        self.cursor = end;
        Ok(output)
    }
    fn byte(&mut self) -> Result<u8> {
        Ok(self.take::<1>()?[0])
    }
    fn signed(&mut self) -> Result<i8> {
        Ok(self.byte()? as i8)
    }
    fn boolean(&mut self) -> Result<bool> {
        match self.byte()? {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err("BOOLEAN"),
        }
    }
    fn word(&mut self) -> Result<u64> {
        finite(u64::from_le_bytes(self.take()?))
    }
    fn words<const N: usize>(&mut self) -> Result<[u64; N]> {
        let mut output = [0; N];
        for word in &mut output {
            *word = self.word()?;
        }
        Ok(output)
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SourcePins {
    pub model: [u8; 32],
    pub public: [u8; 32],
    pub state: [u8; 32],
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Observation {
    pub source_tick: u8,
    pub observation_tick: u8,
    pub value: u8,
    pub reliability_word: u64,
}
#[derive(Clone, Debug)]
pub struct Controller {
    pub tick: u8,
    pub budget: u8,
    pub broken: bool,
    pub pending: Option<(u8, u8)>,
    pub last_symbol: i8,
    pub last_reliability_word: u64,
    pub elapsed_word: u64,
    pub charges_word: u64,
    pub terminal: bool,
    pub submitted: Option<u8>,
    pub history: Vec<Observation>,
}
#[derive(Clone, Debug)]
pub struct Slot {
    pub duration_word: u64,
    pub drive: i8,
    pub reliability_word: u64,
    pub read_price_word: u64,
    pub read_delay: u8,
    pub transition_row_major_words: [u64; 1089],
}
#[derive(Clone, Debug)]
pub struct LawCapsule33 {
    sources: SourcePins,
    coordinates_words: [u64; 33],
    confusion_row_major_words: [u64; 4],
    slots: Vec<Slot>,
    prior_distance_word: u64,
    latency_word: u64,
    repair_word: u64,
    failure_word: u64,
    controller: Controller,
}

/// The expected pins must come from a frozen trusted controller, not an
/// unauthenticated external caller. This function only compares byte identities
/// embedded by the Python extractor; it does not certify the original bytes.
pub fn decode_capsule(bytes: &[u8], expected: &SourcePins) -> Result<LawCapsule33> {
    if bytes.len() > 54000 {
        return Err("CAPSULE_SIZE");
    }
    let mut r = Reader {
        data: bytes,
        cursor: 0,
    };
    if &r.take::<8>()? != b"H33CAP1\n" {
        return Err("MAGIC");
    }
    let sources = SourcePins {
        model: r.take()?,
        public: r.take()?,
        state: r.take()?,
    };
    if &sources != expected {
        return Err("SOURCE_PINS");
    }
    let coordinates_words = r.words()?;
    let confusion_row_major_words = r.words()?;
    for word in confusion_row_major_words {
        nonnegative(word)?;
    }
    let mut slots = Vec::with_capacity(6);
    for _ in 0..6 {
        let duration_word = between(r.word()?, 0, TWO)?;
        if duration_word & ABS == 0 {
            return Err("ZERO_DURATION");
        }
        let drive = r.signed()?;
        if !(-1..=1).contains(&drive) {
            return Err("DRIVE");
        }
        let reliability_word = between(r.word()?, HALF, ONE)?;
        let read_price_word = nonnegative(r.word()?)?;
        let read_delay = r.byte()?;
        if !(1..=2).contains(&read_delay) {
            return Err("DELAY");
        }
        let transition_row_major_words = r.words()?;
        for word in transition_row_major_words {
            nonnegative(word)?;
        }
        slots.push(Slot {
            duration_word,
            drive,
            reliability_word,
            read_price_word,
            read_delay,
            transition_row_major_words,
        });
    }
    let prior_distance_word = r.word()?;
    if ![
        0x3fc0_0000_0000_0000,
        0x3fd8_0000_0000_0000,
        0x3fe8_0000_0000_0000,
    ]
    .contains(&prior_distance_word)
    {
        return Err("PRIOR_DISTANCE");
    }
    let latency_word = nonnegative(r.word()?)?;
    let repair_word = nonnegative(r.word()?)?;
    let failure_word = between(r.word()?, 0, ONE)?;
    let tick = r.byte()?;
    let budget = r.byte()?;
    let broken = r.boolean()?;
    if tick > 6 || budget > 3 {
        return Err("CONTROLLER_RANGE");
    }
    let has_pending = r.boolean()?;
    let source = r.byte()?;
    let due = r.byte()?;
    let pending = if has_pending {
        if source >= 6
            || !(source < tick && tick < due && due <= 6)
            || source + slots[source as usize].read_delay != due
            || broken
        {
            return Err("PENDING_TIMING");
        }
        Some((source, due))
    } else {
        if source != 255 || due != 255 {
            return Err("ABSENT_PENDING_ENCODING");
        }
        None
    };
    let last_symbol = r.signed()?;
    if !(-1..=1).contains(&last_symbol) {
        return Err("LAST_SYMBOL");
    }
    let last_reliability_word = between(r.word()?, HALF, ONE)?;
    let elapsed_word = nonnegative(r.word()?)?;
    let charges_word = nonnegative(r.word()?)?;
    let terminal = r.boolean()?;
    let raw_submitted = r.signed()?;
    let submitted = match raw_submitted {
        -1 => None,
        0 => Some(0),
        1 => Some(1),
        _ => return Err("SUBMITTED"),
    };
    if (!terminal && submitted.is_some()) || (terminal && pending.is_some()) {
        return Err("TERMINAL_FIELDS");
    }
    let count = r.byte()?;
    if count > 3 {
        return Err("HISTORY_CAP");
    }
    let mut history = Vec::with_capacity(count as usize);
    let mut previous = 0;
    for _ in 0..count {
        let source_tick = r.byte()?;
        let observation_tick = r.byte()?;
        let value = r.byte()?;
        let reliability_word = between(r.word()?, HALF, ONE)?;
        if source_tick >= 6
            || observation_tick <= previous
            || observation_tick > tick
            || value > 1
            || source_tick + slots[source_tick as usize].read_delay != observation_tick
            || slots[(observation_tick - 1) as usize].reliability_word != reliability_word
        {
            return Err("HISTORY_FIELDS");
        }
        history.push(Observation {
            source_tick,
            observation_tick,
            value,
            reliability_word,
        });
        previous = observation_tick;
    }
    let expected_last = history
        .last()
        .map_or((0, HALF), |o| (2 * o.value as i8 - 1, o.reliability_word));
    if (last_symbol, last_reliability_word) != expected_last || r.cursor != bytes.len() {
        return Err("LAST_OR_TRAILING_BYTES");
    }
    let controller = Controller {
        tick,
        budget,
        broken,
        pending,
        last_symbol,
        last_reliability_word,
        elapsed_word,
        charges_word,
        terminal,
        submitted,
        history,
    };
    Ok(LawCapsule33 {
        sources,
        coordinates_words,
        confusion_row_major_words,
        slots,
        prior_distance_word,
        latency_word,
        repair_word,
        failure_word,
        controller,
    })
}

/// b is an independent coordinate; no sum(m) or normalization is substituted.
/// This new point is NOT automatically authenticated as a retained model mass.
#[derive(Clone, Debug)]
pub struct Chart33 {
    mass_words: [u64; 33],
    b_word: u64,
}
impl Chart33 {
    pub fn from_words(mass_words: [u64; 33], b_word: u64) -> Result<Self> {
        for word in mass_words {
            nonnegative(word)?;
        }
        nonnegative(b_word)?;
        if b_word & ABS == 0 {
            return Err("NONPOSITIVE_B");
        }
        Ok(Self { mass_words, b_word })
    }
    pub fn words(&self) -> (&[u64; 33], u64) {
        (&self.mass_words, self.b_word)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Outcome {
    NoDue,
    Failure,
    Success(u8),
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HomogeneousMap {
    /// (T^T m,b)
    AdvancePreserveB,
    /// (f T^T m,f b)
    FailureScaleBoth,
    /// ((1-f) D_y T^T m,(1-f) 1^T D_y T^T m)
    SuccessSumMappedMass(u8),
}
#[derive(Clone, Debug)]
pub struct ChargeRecipe {
    pub old_charges_word: u64,
    pub old_elapsed_word: u64,
    pub extra_fee_word: Option<u64>,
    pub latency_word: u64,
    pub duration_word: u64,
    // Exact source-F64 recipe, NOT evaluated by this adapter:
    // temp=old if no extra else RN(old+extra);
    // latency=RN(latency_price*duration); after=RN(temp+latency);
    // edge_fee=RN(after-old); elapsed'=RN(old_elapsed+duration).
}
#[derive(Clone, Debug)]
pub struct BranchPlan {
    pub outcome: Outcome,
    pub map: HomogeneousMap,
    pub transition_slot: u8,
    pub completion_tick: Option<u8>,
    pub completion_reliability_word: Option<u64>,
    pub next_tick: u8,
    pub next_budget: u8,
    pub next_broken: bool,
    pub next_pending: Option<(u8, u8)>,
    pub next_last_symbol: i8,
    pub next_last_reliability_word: u64,
    pub append_observation: Option<Observation>,
    pub cost: ChargeRecipe,
}
impl LawCapsule33 {
    pub fn sources(&self) -> &SourcePins {
        &self.sources
    }
    pub fn controller(&self) -> &Controller {
        &self.controller
    }
    pub fn slots(&self) -> &[Slot] {
        &self.slots
    }
    pub fn coordinates(&self) -> &[u64; 33] {
        &self.coordinates_words
    }
    pub fn confusion(&self) -> &[u64; 4] {
        &self.confusion_row_major_words
    }
    pub fn prior_distance_word(&self) -> u64 {
        self.prior_distance_word
    }
    pub fn failure_word(&self) -> u64 {
        self.failure_word
    }
    pub fn legal(&self) -> [bool; 6] {
        let c = &self.controller;
        if c.terminal {
            return [false; 6];
        }
        let before = c.tick < 6;
        let read = before
            && c.budget > 0
            && !c.broken
            && c.pending.is_none()
            && c.tick + self.slots[c.tick as usize].read_delay <= 6;
        [true, before, read, before && c.broken, true, true]
    }
    pub fn continuation_plan(&self, action: u8) -> Result<Vec<BranchPlan>> {
        if !(1..=3).contains(&action) || !self.legal()[action as usize] {
            return Err("ILLEGAL_CONTINUATION");
        }
        let c = &self.controller;
        let slot = &self.slots[c.tick as usize];
        let next_budget = if action == 2 { c.budget - 1 } else { c.budget };
        let pending = if action == 2 {
            Some((c.tick, c.tick + slot.read_delay))
        } else {
            c.pending
        };
        let due = pending.filter(|(_, due)| *due == c.tick + 1);
        let outcomes = if due.is_some() {
            vec![Outcome::Failure, Outcome::Success(0), Outcome::Success(1)]
        } else {
            vec![Outcome::NoDue]
        };
        let cost = ChargeRecipe {
            old_charges_word: c.charges_word,
            old_elapsed_word: c.elapsed_word,
            extra_fee_word: match action {
                2 => Some(slot.read_price_word),
                3 => Some(self.repair_word),
                _ => None,
            },
            latency_word: self.latency_word,
            duration_word: slot.duration_word,
        };
        let mut result = Vec::with_capacity(outcomes.len());
        for outcome in outcomes {
            let completion_tick = due.map(|(_, due)| due);
            let mut next_broken = if action == 3 { false } else { c.broken };
            let mut append_observation = None;
            let map = match outcome {
                Outcome::NoDue => HomogeneousMap::AdvancePreserveB,
                Outcome::Failure => {
                    next_broken = true;
                    HomogeneousMap::FailureScaleBoth
                }
                Outcome::Success(y) => {
                    let (source_tick, observation_tick) = due.ok_or("INTERNAL_MISSING_DUE")?;
                    append_observation = Some(Observation {
                        source_tick,
                        observation_tick,
                        value: y,
                        reliability_word: self.slots[(observation_tick - 1) as usize]
                            .reliability_word,
                    });
                    HomogeneousMap::SuccessSumMappedMass(y)
                }
            };
            result.push(BranchPlan {
                outcome,
                map,
                transition_slot: c.tick,
                completion_tick,
                completion_reliability_word: completion_tick
                    .map(|t| self.slots[(t - 1) as usize].reliability_word),
                next_tick: c.tick + 1,
                next_budget,
                next_broken,
                next_pending: if due.is_some() { None } else { pending },
                next_last_symbol: append_observation
                    .as_ref()
                    .map_or(c.last_symbol, |o| 2 * o.value as i8 - 1),
                next_last_reliability_word: append_observation
                    .as_ref()
                    .map_or(c.last_reliability_word, |o| o.reliability_word),
                append_observation,
                cost: cost.clone(),
            });
        }
        Ok(result)
    }
    pub fn quality_authority(&self) -> bool {
        false
    }
    pub fn original_input_authentication_authority(&self) -> bool {
        false
    }
    pub fn row_sum_tolerance_certified(&self) -> bool {
        false
    }
    pub fn state_reachability_certified(&self) -> bool {
        false
    }
}

// Full-tree DRAFT extension. The original 5b84 adapter above is unchanged.
// A successor can only be derived from this law's legal plan and the opaque
// literal fee returned by source_interface::literal_fee.
impl LawCapsule33 {
    pub fn latency_word(&self) -> u64 {
        self.latency_word
    }
    pub fn repair_word(&self) -> u64 {
        self.repair_word
    }
    pub(crate) fn require_initial_controller(&self) -> Result<()> {
        let c = &self.controller;
        if c.tick != 0
            || c.budget != 3
            || c.broken
            || c.pending.is_some()
            || c.last_symbol != 0
            || c.last_reliability_word != HALF
            || c.elapsed_word != 0
            || c.charges_word != 0
            || c.terminal
            || c.submitted.is_some()
            || !c.history.is_empty()
        {
            return Err("INITIAL_CONTROLLER_REQUIRED");
        }
        Ok(())
    }
    pub(crate) fn literal_successor(
        &self,
        action: u8,
        outcome: Outcome,
        fee: &crate::source_interface::LiteralFee,
    ) -> Result<Self> {
        let plan = self
            .continuation_plan(action)?
            .into_iter()
            .find(|p| p.outcome == outcome)
            .ok_or("DERIVED_OUTCOME_REQUIRED")?;
        let a = &plan.cost;
        let b = fee.recipe();
        if a.old_charges_word != b.old_charges_word
            || a.old_elapsed_word != b.old_elapsed_word
            || a.extra_fee_word != b.extra_fee_word
            || a.latency_word != b.latency_word
            || a.duration_word != b.duration_word
        {
            return Err("COMPLETE_LITERAL_RECIPE_REQUIRED");
        }
        nonnegative(fee.after_charges_word())?;
        nonnegative(fee.after_elapsed_word())?;
        nonnegative(fee.edge_fee_word())?;
        let mut next = self.clone();
        next.controller = Controller {
            tick: plan.next_tick,
            budget: plan.next_budget,
            broken: plan.next_broken,
            pending: plan.next_pending,
            last_symbol: plan.next_last_symbol,
            last_reliability_word: plan.next_last_reliability_word,
            elapsed_word: fee.after_elapsed_word(),
            charges_word: fee.after_charges_word(),
            terminal: false,
            submitted: None,
            history: self.controller.history.clone(),
        };
        if let Some(observation) = plan.append_observation {
            if next.controller.history.len() >= 3 {
                return Err("HISTORY_CAP");
            }
            next.controller.history.push(observation);
        }
        Ok(next)
    }
}
