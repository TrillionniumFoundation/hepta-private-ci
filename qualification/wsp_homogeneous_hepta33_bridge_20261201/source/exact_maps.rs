//! DRAFT exact-real materializer for the admitted 33-mass word interface.
//! Never executed. This is not the original F64 filter/fee implementation.
//! Source truth, original-state reachability and quality authority stay false.

use crate::law_adapter::BranchPlan;
use crate::law_adapter::ChargeRecipe;
use crate::law_adapter::Chart33;
use crate::law_adapter::HomogeneousMap;
use crate::law_adapter::LawCapsule33;
use crate::law_adapter::Outcome;
use crate::law_adapter::SourcePins;
use crate::wide_dyadic::Dyadic;
use crate::wide_dyadic::Refusal;
use crate::wide_dyadic::Work;

const MASS: usize = 33;
const WIDTH: usize = 34;
const SIGN: u64 = 1 << 63;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Error {
    Arithmetic(Refusal),
    Structural(&'static str),
}
impl From<Refusal> for Error {
    fn from(value: Refusal) -> Self {
        Self::Arithmetic(value)
    }
}

#[derive(Clone, Debug, Default)]
pub struct Prefix {
    pub phase: &'static str,
    pub row: usize,
    pub column: usize,
    pub completed: Vec<Dyadic>,
    pub current_sum: Option<Dyadic>,
}
impl Prefix {
    fn begin(&mut self, phase: &'static str) -> Result<(), Error> {
        if !self.phase.is_empty() || !self.completed.is_empty() || self.current_sum.is_some() {
            return Err(Error::Structural("FRESH_PREFIX_REQUIRED"));
        }
        self.phase = phase;
        Ok(())
    }
}

#[derive(Clone, Debug)]
pub struct ExactMap33 {
    sources: SourcePins,
    plan: BranchPlan,
    row_major: Vec<Dyadic>,
}
impl ExactMap33 {
    pub fn plan(&self) -> &BranchPlan {
        &self.plan
    }
    pub fn row_major(&self) -> &[Dyadic] {
        &self.row_major
    }
    pub fn source_f64_equivalence_certified(&self) -> bool {
        false
    }
    pub fn quality_authority(&self) -> bool {
        false
    }
}

#[derive(Clone, Debug)]
pub struct Alpha34 {
    coefficients: Vec<Dyadic>,
}
impl Alpha34 {
    pub fn coefficients(&self) -> &[Dyadic] {
        &self.coefficients
    }
    pub fn quality_authority(&self) -> bool {
        false
    }
}

#[derive(Clone, Debug)]
pub struct Point34 {
    coordinates: Vec<Dyadic>,
}
impl Point34 {
    pub fn coordinates(&self) -> &[Dyadic] {
        &self.coordinates
    }
}

fn zero(work: &mut Work) -> Result<Dyadic, Error> {
    Ok(Dyadic::from_scaled_i64(0, 0, work)?)
}
fn one(work: &mut Work) -> Result<Dyadic, Error> {
    Ok(Dyadic::from_scaled_i64(1, 0, work)?)
}
fn word(value: u64, work: &mut Work) -> Result<Dyadic, Error> {
    Ok(Dyadic::from_f64_word(value, work)?)
}

/// The chart is separately admitted b>0, m>=0. Its original-source identity is
/// not supplied by this function. No sum(m) is substituted for its b coordinate.
pub fn decode_chart(
    chart: &Chart33,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<Point34, Error> {
    prefix.begin("chart_decode")?;
    let (mass, b) = chart.words();
    for (i, value) in mass.iter().copied().chain(core::iter::once(b)).enumerate() {
        prefix.column = i;
        prefix.completed.push(word(value, work)?);
    }
    prefix.phase = "chart_complete";
    Ok(Point34 {
        coordinates: prefix.completed.clone(),
    })
}

/// Source equation emission=(noise(reliability) * confusion)[coordinate>0].
/// This uses exact algebra on the stored finite words. It does not substitute
/// for the original checked_mm RN64 two-product reduction.
fn emission(
    law: &LawCapsule33,
    tick: usize,
    y: usize,
    work: &mut Work,
) -> Result<Vec<Dyadic>, Error> {
    let slot = law
        .slots()
        .get(tick)
        .ok_or(Error::Structural("TRANSITION_SLOT"))?;
    let reliability = word(slot.reliability_word, work)?;
    let complement = one(work)?.subtract(&reliability, work)?;
    let c0 = word(law.confusion()[y], work)?;
    let c1 = word(law.confusion()[2 + y], work)?;
    let negative = reliability
        .multiply(&c0, work)?
        .add(&complement.multiply(&c1, work)?, work)?;
    let positive = complement
        .multiply(&c0, work)?
        .add(&reliability.multiply(&c1, work)?, work)?;
    Ok(law
        .coordinates()
        .iter()
        .map(|&coordinate| {
            if coordinate & SIGN == 0 && coordinate & !SIGN != 0 {
                positive.clone()
            } else {
                negative.clone()
            }
        })
        .collect())
}

/// Derive the branch itself from the admitted capsule/action; never trust a
/// caller-created BranchPlan. Full returned coefficient prefix survives refusal.
pub fn derive_map(
    law: &LawCapsule33,
    action: u8,
    outcome: Outcome,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<ExactMap33, Error> {
    prefix.begin("branch_map")?;
    let mut plans = law.continuation_plan(action).map_err(Error::Structural)?;
    let selected = plans
        .iter()
        .position(|p| p.outcome == outcome)
        .ok_or(Error::Structural("OUTCOME"))?;
    let plan = plans.swap_remove(selected);
    let slot = law
        .slots()
        .get(plan.transition_slot as usize)
        .ok_or(Error::Structural("TRANSITION_SLOT"))?;
    let unit = one(work)?;
    let failure = word(law.failure_word(), work)?;
    let success = unit.subtract(&failure, work)?;
    let factors = match plan.map {
        HomogeneousMap::AdvancePreserveB => vec![unit.clone(); MASS],
        HomogeneousMap::FailureScaleBoth => vec![failure.clone(); MASS],
        HomogeneousMap::SuccessSumMappedMass(y) => {
            let mut output = Vec::with_capacity(MASS);
            for e in emission(law, plan.transition_slot as usize, y as usize, work)? {
                output.push(success.multiply(&e, work)?);
            }
            output
        }
    };
    let mut sums = vec![zero(work)?; MASS];
    for (destination, factor) in factors.iter().enumerate() {
        prefix.row = destination;
        for source in 0..MASS {
            prefix.column = source;
            let transition = word(
                slot.transition_row_major_words[source * MASS + destination],
                work,
            )?;
            let value = factor.multiply(&transition, work)?;
            prefix.completed.push(value.clone());
            if matches!(plan.map, HomogeneousMap::SuccessSumMappedMass(_)) {
                prefix.current_sum = Some(sums[source].clone());
                sums[source] = sums[source].add(&value, work)?;
                prefix.current_sum = Some(sums[source].clone());
            }
        }
        prefix.column = MASS;
        prefix.completed.push(zero(work)?);
    }
    prefix.row = MASS;
    for (source, sum) in sums.into_iter().enumerate() {
        prefix.column = source;
        prefix.completed.push(sum);
    }
    prefix.column = MASS;
    prefix.completed.push(match plan.map {
        HomogeneousMap::AdvancePreserveB => unit,
        HomogeneousMap::FailureScaleBoth => failure,
        HomogeneousMap::SuccessSumMappedMass(_) => zero(work)?,
    });
    if prefix.completed.len() != WIDTH * WIDTH {
        return Err(Error::Structural("COMPLETE_MAP"));
    }
    prefix.phase = "branch_map_complete";
    Ok(ExactMap33 {
        sources: law.sources().clone(),
        plan,
        row_major: prefix.completed.clone(),
    })
}

pub fn apply(
    map: &ExactMap33,
    point: &Point34,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<Point34, Error> {
    prefix.begin("map_point")?;
    if map.row_major.len() != WIDTH * WIDTH || point.coordinates.len() != WIDTH {
        return Err(Error::Structural("COMPLETE_DIMENSIONS"));
    }
    for row in 0..WIDTH {
        prefix.row = row;
        let mut sum = zero(work)?;
        prefix.current_sum = Some(sum.clone());
        for column in 0..WIDTH {
            prefix.column = column;
            let product =
                map.row_major[row * WIDTH + column].multiply(&point.coordinates[column], work)?;
            sum = sum.add(&product, work)?;
            prefix.current_sum = Some(sum.clone());
        }
        prefix.completed.push(sum);
    }
    prefix.phase = "map_point_complete";
    Ok(Point34 {
        coordinates: prefix.completed.clone(),
    })
}

/// Exact-real counterpart of the full stored charge recipe. All old-prefix
/// fields are consumed and returned. The difference may differ from the original
/// source's separately rounded additions/multiply/subtraction; that gate is OPEN.
#[derive(Clone, Debug)]
pub struct ExactFeeRecipe {
    recipe: ChargeRecipe,
    old_charges: Dyadic,
    extra_applied: Dyadic,
    latency_cost: Dyadic,
    new_charges: Dyadic,
    edge_fee: Dyadic,
    new_elapsed: Dyadic,
}
impl ExactFeeRecipe {
    pub fn source_f64_equivalence_certified(&self) -> bool {
        false
    }
    pub fn edge_fee(&self) -> &Dyadic {
        &self.edge_fee
    }
    pub fn trace(&self) -> [&Dyadic; 6] {
        [
            &self.old_charges,
            &self.extra_applied,
            &self.latency_cost,
            &self.new_charges,
            &self.edge_fee,
            &self.new_elapsed,
        ]
    }
}
pub fn exact_fee(
    map: &ExactMap33,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<ExactFeeRecipe, Error> {
    prefix.begin("exact_fee_recipe")?;
    let c = &map.plan.cost;
    let old_charges = word(c.old_charges_word, work)?;
    prefix.completed.push(old_charges.clone());
    let extra_applied = match c.extra_fee_word {
        Some(x) => old_charges.add(&word(x, work)?, work)?,
        None => old_charges.clone(),
    };
    prefix.completed.push(extra_applied.clone());
    let latency_cost = word(c.latency_word, work)?.multiply(&word(c.duration_word, work)?, work)?;
    prefix.completed.push(latency_cost.clone());
    let new_charges = extra_applied.add(&latency_cost, work)?;
    prefix.completed.push(new_charges.clone());
    let edge_fee = new_charges.subtract(&old_charges, work)?;
    prefix.completed.push(edge_fee.clone());
    let new_elapsed = word(c.old_elapsed_word, work)?.add(&word(c.duration_word, work)?, work)?;
    prefix.completed.push(new_elapsed.clone());
    prefix.phase = "exact_fee_complete";
    Ok(ExactFeeRecipe {
        recipe: c.clone(),
        old_charges,
        extra_applied,
        latency_cost,
        new_charges,
        edge_fee,
        new_elapsed,
    })
}

/// (0,0,0), (−2g,+1), (+2g,−1) for STOP, SUBMIT_0, SUBMIT_1.
/// g is the exact future-table forecast of coordinate>0 at the fixed deadline6.
fn terminal_at(
    law: &LawCapsule33,
    tick: usize,
    action: u8,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<Alpha34, Error> {
    prefix.begin("terminal_alpha")?;
    if !matches!(action, 0 | 4 | 5) || tick > 6 {
        return Err(Error::Structural("ILLEGAL_TERMINAL"));
    }
    if action == 0 {
        prefix.completed = vec![zero(work)?; WIDTH];
    } else {
        let mut g: Vec<Dyadic> = law
            .coordinates()
            .iter()
            .map(|&coordinate| {
                if coordinate & SIGN == 0 && coordinate & !SIGN != 0 {
                    one(work)
                } else {
                    zero(work)
                }
            })
            .collect::<Result<_, _>>()?;
        for tick in (tick..law.slots().len()).rev() {
            let table = &law.slots()[tick].transition_row_major_words;
            let mut next = Vec::with_capacity(MASS);
            for source in 0..MASS {
                prefix.row = tick * MASS + source;
                let mut sum = zero(work)?;
                prefix.current_sum = Some(sum.clone());
                for destination in 0..MASS {
                    prefix.column = destination;
                    let product = word(table[source * MASS + destination], work)?
                        .multiply(&g[destination], work)?;
                    sum = sum.add(&product, work)?;
                    prefix.current_sum = Some(sum.clone());
                }
                next.push(sum);
            }
            g = next;
        }
        let factor = Dyadic::from_scaled_i64(if action == 4 { -2 } else { 2 }, 0, work)?;
        for (i, coefficient) in g.into_iter().enumerate() {
            prefix.column = i;
            prefix.completed.push(factor.multiply(&coefficient, work)?);
        }
        prefix.completed.push(Dyadic::from_scaled_i64(
            if action == 4 { 1 } else { -1 },
            0,
            work,
        )?);
    }
    prefix.phase = "terminal_alpha_complete";
    Ok(Alpha34 {
        coefficients: prefix.completed.clone(),
    })
}

/// Terminal functional at the current admitted, nonterminal controller.
pub fn terminal(
    law: &LawCapsule33,
    action: u8,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<Alpha34, Error> {
    if action > 5 || !law.legal()[action as usize] {
        return Err(Error::Structural("ILLEGAL_TERMINAL"));
    }
    terminal_at(law, law.controller().tick as usize, action, prefix, work)
}

/// Terminal functional at this derived branch's successor tick. It does not
/// recompute the child's filter or pretend that the old tick's forecast applies.
pub fn terminal_after(
    law: &LawCapsule33,
    map: &ExactMap33,
    action: u8,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<Alpha34, Error> {
    if &map.sources != law.sources() || map.plan.transition_slot != law.controller().tick {
        return Err(Error::Structural("SAME_CAPSULE_BRANCH_REQUIRED"));
    }
    terminal_at(law, map.plan.next_tick as usize, action, prefix, work)
}

fn same_recipe(a: &ChargeRecipe, b: &ChargeRecipe) -> bool {
    a.old_charges_word == b.old_charges_word
        && a.old_elapsed_word == b.old_elapsed_word
        && a.extra_fee_word == b.extra_fee_word
        && a.latency_word == b.latency_word
        && a.duration_word == b.duration_word
}

/// One branch pullback M^T (alpha − fee*e_b). Branch weights are in M;
// subtracting fee*b at the parent instead would change the source law.
pub fn pullback(
    map: &ExactMap33,
    child: &Alpha34,
    fee: &ExactFeeRecipe,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<Alpha34, Error> {
    prefix.begin("pullback")?;
    if child.coefficients.len() != WIDTH {
        return Err(Error::Structural("COMPLETE_ALPHA"));
    }
    if !same_recipe(&fee.recipe, &map.plan.cost) {
        return Err(Error::Structural("SAME_BRANCH_FEE_REQUIRED"));
    }
    let mut charged = child.coefficients.clone();
    charged[MASS] = charged[MASS].subtract(&fee.edge_fee, work)?;
    for source in 0..WIDTH {
        prefix.row = source;
        let mut sum = zero(work)?;
        prefix.current_sum = Some(sum.clone());
        for destination in 0..WIDTH {
            prefix.column = destination;
            let product = map.row_major[destination * WIDTH + source]
                .multiply(&charged[destination], work)?;
            sum = sum.add(&product, work)?;
            prefix.current_sum = Some(sum.clone());
        }
        prefix.completed.push(sum);
    }
    prefix.phase = "pullback_complete";
    Ok(Alpha34 {
        coefficients: prefix.completed.clone(),
    })
}

pub fn evaluate(
    alpha: &Alpha34,
    point: &Point34,
    prefix: &mut Prefix,
    work: &mut Work,
) -> Result<Dyadic, Error> {
    prefix.begin("alpha_point")?;
    let mut sum = zero(work)?;
    prefix.current_sum = Some(sum.clone());
    for i in 0..WIDTH {
        prefix.column = i;
        let product = alpha.coefficients[i].multiply(&point.coordinates[i], work)?;
        sum = sum.add(&product, work)?;
        prefix.current_sum = Some(sum.clone());
    }
    prefix.completed.push(sum.clone());
    prefix.phase = "alpha_point_complete";
    Ok(sum)
}
