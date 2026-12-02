//! DRAFT source-shaped RN64 fee and filter reference over admitted capsule words.
//! No NN, exp, optimizer, Bellman/policy DP or I/O. No authority is exported.
use crate::law_adapter::ChargeRecipe;
use crate::law_adapter::LawCapsule33;
use crate::literal64::Error as RnError;
use crate::literal64::Work;
use crate::literal64::HALF;
use crate::literal64::ONE;
use crate::literal64::SIGN;
use crate::literal64::{self as rn};

type Result<T> = core::result::Result<T, Error>;
const TWO: u64 = 0x4000_0000_0000_0000;
#[derive(Clone, Debug)]
pub enum Error {
    RN(RnError),
    Source(&'static str),
    PrefixCap,
}
impl From<RnError> for Error {
    fn from(e: RnError) -> Self {
        Self::RN(e)
    }
}
#[derive(Clone, Debug)]
pub struct Stage {
    pub label: &'static str,
    pub tick: u8,
    pub words: Vec<u64>,
}
#[derive(Clone, Debug, Default)]
pub struct Prefix {
    pub phase: &'static str,
    pub tick: u8,
    pub coordinate: usize,
    pub current_accumulator: Option<u64>,
    pub current_output: Vec<u64>,
    pub returned: Vec<Stage>,
}
impl Prefix {
    fn start(&mut self, phase: &'static str, tick: u8) {
        self.phase = phase;
        self.tick = tick;
        self.coordinate = 0;
        self.current_accumulator = None;
        self.current_output.clear();
    }
    fn retain(&mut self, label: &'static str, tick: u8, words: &[u64]) -> Result<()> {
        if self.returned.len() >= 96 {
            return Err(Error::PrefixCap);
        }
        self.returned.push(Stage {
            label,
            tick,
            words: words.to_vec(),
        });
        Ok(())
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Normalization {
    /// NumpyPolicy.represent: one returned contiguous denominator.
    DeploymentOnce,
    /// Oracle._uncached_mass: guard sum, then a second sum for division.
    OracleGuardThenSecondSum,
}
#[derive(Clone, Debug)]
pub struct LiteralFee {
    recipe: ChargeRecipe,
    after_extra: u64,
    after_elapsed: u64,
    latency_product: u64,
    after_charges: u64,
    edge_fee: u64,
}
impl LiteralFee {
    pub fn recipe(&self) -> &ChargeRecipe {
        &self.recipe
    }
    pub fn edge_fee_word(&self) -> u64 {
        self.edge_fee
    }
    pub fn after_charges_word(&self) -> u64 {
        self.after_charges
    }
    pub fn after_elapsed_word(&self) -> u64 {
        self.after_elapsed
    }
    pub fn trace_words(&self) -> [u64; 5] {
        [
            self.after_extra,
            self.after_elapsed,
            self.latency_product,
            self.after_charges,
            self.edge_fee,
        ]
    }
    pub fn machine_or_original_input_authority(&self) -> bool {
        false
    }
}

/// Derive the full charge recipe from the actual legal continuation action.
/// In particular, old charges are never replaced by zero for a cache key.
pub fn literal_fee(
    law: &LawCapsule33,
    action: u8,
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<LiteralFee> {
    prefix.start("SOURCE_CHARGE_RECIPE", law.controller().tick);
    let plans = law.continuation_plan(action).map_err(Error::Source)?;
    let recipe = plans
        .first()
        .ok_or(Error::Source("EMPTY_LEGAL_PLAN"))?
        .cost
        .clone();
    let after_extra = match recipe.extra_fee_word {
        Some(extra) => rn::add(recipe.old_charges_word, extra, work)?,
        None => recipe.old_charges_word,
    };
    prefix.current_output.push(after_extra);
    // Original successor updates elapsed before latency-product/charge.
    let after_elapsed = rn::add(recipe.old_elapsed_word, recipe.duration_word, work)?;
    prefix.current_output.push(after_elapsed);
    let latency_product = rn::multiply(recipe.latency_word, recipe.duration_word, work)?;
    prefix.current_output.push(latency_product);
    let after_charges = rn::add(after_extra, latency_product, work)?;
    prefix.current_output.push(after_charges);
    let edge_fee = rn::subtract(after_charges, recipe.old_charges_word, work)?;
    prefix.current_output.push(edge_fee);
    let result = LiteralFee {
        recipe,
        after_extra,
        after_elapsed,
        latency_product,
        after_charges,
        edge_fee,
    };
    prefix.retain(
        "source_fee_trace",
        law.controller().tick,
        &result.trace_words(),
    )?;
    Ok(result)
}
fn exact_grid_word(n: i32) -> u64 {
    if n == 0 {
        return 0;
    }
    let m = n.unsigned_abs() as u64;
    let k = 63 - m.leading_zeros();
    let exponent = k as i32 - 4;
    let mantissa = m << (52 - k);
    (if n < 0 { SIGN } else { 0 }) | (((exponent + 1023) as u64) << 52) | (mantissa - (1u64 << 52))
}
pub fn require_original_grid(law: &LawCapsule33) -> Result<()> {
    for i in 0..31 {
        if law.coordinates()[i] != exact_grid_word(i as i32 - 15) {
            return Err(Error::Source("ORIGINAL31_INTERIOR_GRID_WORDS"));
        }
    }
    if law.coordinates()[31..] != [SIGN | ONE, ONE] {
        return Err(Error::Source("ORIGINAL_ENDPOINT_ORDER"));
    }
    Ok(())
}
fn original_prior(law: &LawCapsule33, work: &mut Work, prefix: &mut Prefix) -> Result<[u64; 33]> {
    // The source's allowed distances are 1/8,3/8,3/4, not7/8.
    // Original prior_mass indexes its31 interior positions directly.
    let positions = match law.prior_distance_word() {
        0x3fc0_0000_0000_0000 => (17, 13),
        0x3fd8_0000_0000_0000 => (21, 9),
        0x3fe8_0000_0000_0000 => (27, 3),
        _ => return Err(Error::Source("ORIGINAL_PRIOR_DISTANCE")),
    };
    let mut result = [0; 33];
    prefix.start("ORIGINAL_PRIOR", 0);
    result[positions.0] = rn::add(result[positions.0], HALF, work)?;
    prefix.current_output = result.to_vec();
    result[positions.1] = rn::add(result[positions.1], HALF, work)?;
    prefix.current_output = result.to_vec();
    prefix.retain("prior", 0, &result)?;
    Ok(result)
}
fn positive(word: u64) -> Result<bool> {
    Ok(rn::numeric_key(word)? > SIGN)
}

/// Explicit two-product plus one-add emission law used by the retained native
/// compatibility source. Python einsum equivalence remains a separate profile
/// obligation; there is no FMA or guessed NumPy universal dispatch claim.
fn emissions(
    law: &LawCapsule33,
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<[[[u64; 2]; 33]; 6]> {
    let mut book = [[[0; 2]; 33]; 6];
    for tick in 0..6 {
        prefix.start("EMISSION2X2", tick as u8);
        let r = law.slots()[tick].reliability_word;
        let a = rn::subtract(ONE, r, work)?;
        let b = rn::subtract(ONE, r, work)?;
        let noise = [[r, a], [b, r]];
        let mut pair = [[0; 2]; 2];
        for row in 0..2 {
            for col in 0..2 {
                prefix.coordinate = 2 * row + col;
                let first = rn::multiply(noise[row][0], law.confusion()[col], work)?;
                prefix.current_accumulator = Some(first);
                let second = rn::multiply(noise[row][1], law.confusion()[2 + col], work)?;
                let sum = rn::add(first, second, work)?;
                pair[row][col] = sum;
                prefix.current_output.push(sum);
            }
        }
        prefix.retain("emission_pairs", tick as u8, &prefix.current_output.clone())?;
        for i in 0..33 {
            book[tick][i] = pair[usize::from(positive(law.coordinates()[i])?)];
        }
    }
    Ok(book)
}
fn transition(
    law: &LawCapsule33,
    tick: u8,
    mass: &[u64; 33],
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<[u64; 33]> {
    let slot = law
        .slots()
        .get(tick as usize)
        .ok_or(Error::Source("TRANSITION_TICK"))?;
    prefix.start("ORDERED_COLUMN_TRANSITION", tick);
    let mut output = [0; 33];
    for j in 0..33 {
        prefix.coordinate = j;
        let mut sum = 0;
        prefix.current_accumulator = Some(sum);
        for i in 0..33 {
            let product = rn::multiply(mass[i], slot.transition_row_major_words[i * 33 + j], work)?;
            sum = rn::add(sum, product, work)?;
            prefix.current_accumulator = Some(sum);
        }
        output[j] = sum;
        prefix.current_output.push(sum);
    }
    prefix.retain("transition", tick + 1, &output)?;
    Ok(output)
}

/// Declared NumPy235 contiguous <=33 branch, including reduction identity+0.
/// Used only for nonnegative probability words. Accepted positive normalization
/// denominators also equal the retained native branch without that final+0.
/// Shape/dispatch equivalence to an installed NumPy is not certified here.
pub fn contiguous_probability_sum(values: &[u64], work: &mut Work) -> Result<u64> {
    if values.len() > 33 {
        return Err(Error::Source("CONTIGUOUS_SUM_SHAPE"));
    }
    for word in values {
        rn::nonnegative(*word)?;
    }
    let mut sum;
    if values.len() < 8 {
        sum = SIGN;
        for word in values {
            sum = rn::add(sum, *word, work)?;
        }
    } else {
        let mut lanes = [0; 8];
        lanes.copy_from_slice(&values[..8]);
        let chunks = (values.len() - 8) / 8;
        for chunk in 0..chunks {
            for lane in 0..8 {
                lanes[lane] = rn::add(lanes[lane], values[8 + 8 * chunk + lane], work)?;
            }
        }
        let a = rn::add(lanes[0], lanes[1], work)?;
        let b = rn::add(lanes[2], lanes[3], work)?;
        let c = rn::add(lanes[4], lanes[5], work)?;
        let d = rn::add(lanes[6], lanes[7], work)?;
        let ab = rn::add(a, b, work)?;
        let cd = rn::add(c, d, work)?;
        sum = rn::add(ab, cd, work)?;
        for word in &values[8 + chunks * 8..] {
            sum = rn::add(sum, *word, work)?;
        }
    }
    Ok(rn::add(0, sum, work)?)
}
#[derive(Clone, Debug)]
pub struct FilterReturn<'a> {
    law: &'a LawCapsule33,
    mass: [u64; 33],
    tick: u8,
    mode: Normalization,
}
impl FilterReturn<'_> {
    pub fn mass_words(&self) -> &[u64; 33] {
        &self.mass
    }
    pub fn tick(&self) -> u8 {
        self.tick
    }
    pub fn normalization_mode(&self) -> Normalization {
        self.mode
    }
    pub fn original_input_or_installed_dispatch_authority(&self) -> bool {
        false
    }
}
pub fn literal_filter<'a>(
    law: &'a LawCapsule33,
    mode: Normalization,
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<FilterReturn<'a>> {
    require_original_grid(law)?;
    // Always build the six selected emissions in this explicit reference.
    // This is not a claim of the original Python lazy/eager cost or call count.
    let emission = emissions(law, work, prefix)?;
    let mut mass = original_prior(law, work, prefix)?;
    for tick in 0..law.controller().tick {
        mass = transition(law, tick, &mass, work, prefix)?;
        if let Some(observation) = law
            .controller()
            .history
            .iter()
            .find(|h| h.observation_tick == tick + 1)
        {
            prefix.start("OBSERVATION_PRODUCT", tick + 1);
            for i in 0..33 {
                prefix.coordinate = i;
                mass[i] = rn::multiply(
                    mass[i],
                    emission[tick as usize][i][observation.value as usize],
                    work,
                )?;
                prefix.current_output.push(mass[i]);
            }
            prefix.retain("unnormalized_observation", tick + 1, &mass)?;
            let first = contiguous_probability_sum(&mass, work)?;
            prefix.retain("normalizer_first", tick + 1, &[first])?;
            if !positive(first)? {
                return Err(Error::Source("IMPOSSIBLE_OBSERVATION"));
            }
            let denominator = if mode == Normalization::OracleGuardThenSecondSum {
                let second = contiguous_probability_sum(&mass, work)?;
                prefix.retain("normalizer_second", tick + 1, &[second])?;
                if second != first {
                    return Err(Error::Source("DETERMINISTIC_SUM_DIFFERED"));
                }
                second
            } else {
                first
            };
            prefix.start("OBSERVATION_DIVISION", tick + 1);
            for i in 0..33 {
                prefix.coordinate = i;
                mass[i] = rn::divide(mass[i], denominator, work)?;
                prefix.current_output.push(mass[i]);
            }
            prefix.retain("normalized_mass", tick + 1, &mass)?;
        }
    }
    prefix.retain("filter_return", law.controller().tick, &mass)?;
    Ok(FilterReturn {
        law,
        mass,
        tick: law.controller().tick,
        mode,
    })
}
pub fn literal_teacher_terminal(
    filtered: &FilterReturn<'_>,
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<[u64; 4]> {
    let law = filtered.law;
    let mut future = filtered.mass;
    for tick in filtered.tick..6 {
        future = transition(law, tick, &future, work, prefix)?;
    }
    let mut event = Vec::with_capacity(16);
    for (word, coordinate) in future.iter().zip(law.coordinates()) {
        if positive(*coordinate)? {
            event.push(*word);
        }
    }
    if event.len() != 16 {
        return Err(Error::Source("ORIGINAL_POSITIVE_GRID_COUNT"));
    }
    prefix.retain("teacher_compressed_event", 6, &event)?;
    let p = contiguous_probability_sum(&event, work)?;
    prefix.retain("teacher_posterior", 6, &[p])?;
    let twice4 = rn::multiply(TWO, p, work)?;
    let submit0 = rn::subtract(ONE, twice4, work)?;
    let twice5 = rn::multiply(TWO, p, work)?;
    let submit1 = rn::subtract(twice5, ONE, work)?;
    let result = [p, 0, submit0, submit1];
    prefix.retain(
        "teacher_terminal_p_STOP_SUBMIT0_SUBMIT1",
        filtered.tick,
        &result,
    )?;
    Ok(result)
}
fn learned_mask_forecast(
    law: &LawCapsule33,
    mass: &[u64; 33],
    tick: u8,
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<[u64; 3]> {
    let thresholds = [SIGN | HALF, 0, HALF];
    let mut output = [0; 3];
    prefix.start("LEARNED_BANK_ORDERED_COLUMNS", tick);
    for j in 0..3 {
        let mut sum = 0;
        prefix.coordinate = j;
        prefix.current_accumulator = Some(sum);
        for i in 0..33 {
            let mask = if rn::numeric_key(law.coordinates()[i])? > rn::numeric_key(thresholds[j])? {
                ONE
            } else {
                0
            };
            let product = rn::multiply(mass[i], mask, work)?;
            sum = rn::add(sum, product, work)?;
            prefix.current_accumulator = Some(sum);
        }
        output[j] = sum;
        prefix.current_output.push(sum);
    }
    prefix.retain("learned_bank_three_thresholds", tick, &output)?;
    Ok(output)
}
pub fn literal_learned_bank9(
    filtered: &FilterReturn<'_>,
    work: &mut Work,
    prefix: &mut Prefix,
) -> Result<[u64; 9]> {
    let law = filtered.law;
    let t = filtered.tick;
    let horizons = [(t + 1).min(6), (t + 2).min(6), 6];
    let mut forecasts: [Option<[u64; 3]>; 7] = [None; 7];
    let mut future = filtered.mass;
    forecasts[t as usize] = Some(learned_mask_forecast(law, &future, t, work, prefix)?);
    for tick in t..6 {
        future = transition(law, tick, &future, work, prefix)?;
        if horizons.contains(&(tick + 1)) {
            forecasts[(tick + 1) as usize] =
                Some(learned_mask_forecast(law, &future, tick + 1, work, prefix)?);
        }
    }
    let mut bank = [0; 9];
    for k in 0..3 {
        bank[3 * k..3 * k + 3].copy_from_slice(
            &forecasts[horizons[k] as usize].ok_or(Error::Source("MISSING_FORECAST"))?,
        );
    }
    prefix.retain("learned_bank9", t, &bank)?;
    Ok(bank)
}
pub fn original_43_public_features_implemented() -> bool {
    false
}
pub fn full_original_table_row_tolerance_certified() -> bool {
    false
}
pub fn homogeneous_equivalence_of_normalized_filter() -> bool {
    false
}
