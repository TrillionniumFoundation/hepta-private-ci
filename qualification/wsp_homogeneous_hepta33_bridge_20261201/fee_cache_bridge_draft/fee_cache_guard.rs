// SPDX-License-Identifier: Apache-2.0
//! DRAFT: sufficient charge-prefix invariance for the original six-slot task.
//! Only public fees/durations and the initial controller are read. No model,
//! matrix, mass, H, head, Bellman evaluation, native float or execution authority.
use crate::law_adapter::Controller;
use crate::law_adapter::LawCapsule33;
use crate::law_adapter::SourcePins;
use crate::literal64 as rn;
use crate::wide_dyadic::Dyadic;
use crate::wide_dyadic::Limits;
use crate::wide_dyadic::Refusal;
use crate::wide_dyadic::Work;
use core::cmp::Ordering;

pub const PROFILE: &str = "hepta33-common-grid-charge-prefix-guard-draft-v1";
pub const SLOT_COUNT: usize = 6;
pub const OUTER_WIDE_OPERATIONS: u64 = 36;
pub const LITERAL_MULTIPLICATIONS: u64 = 6;
const MAX_F64: u64 = 0x7fef_ffff_ffff_ffff;

#[derive(Clone, Debug)]
pub enum Error {
    Exact(Refusal),
    Literal(rn::Error),
    Source(&'static str),
    PrefixReused,
    CounterOverflow,
}
impl From<Refusal> for Error {
    fn from(error: Refusal) -> Self {
        Self::Exact(error)
    }
}
impl From<rn::Error> for Error {
    fn from(error: rn::Error) -> Self {
        Self::Literal(error)
    }
}
type Result<T> = core::result::Result<T, Error>;

#[derive(Clone, Debug)]
pub struct Budget {
    pub exact: Work,
    pub literal: rn::Work,
}
impl Budget {
    pub fn new() -> Result<Self> {
        Ok(Self {
            exact: Work::new(Limits {
                magnitude_bits: 4096,
                absolute_exponent: 4096,
                operation_attempts: 64,
                limb_iterations: 1_000_000,
            })?,
            literal: rn::Work::new(6, 64_000)?,
        })
    }
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Counts {
    /// attempted, returned, limb-attempted, limb-admitted.
    pub outer_exact: [u64; 4],
    /// attempted, returned, bit-attempted, bit-admitted, integer-ratio steps.
    pub literal: [u64; 5],
    /// Literal arithmetic's distinct nested exact workspace; not part of the36.
    pub literal_nested_exact: [u64; 4],
}
fn exact_counts(work: &Work) -> [u64; 4] {
    [
        work.operations_attempted,
        work.operations_returned,
        work.limb_iterations_attempted,
        work.limb_iterations_admitted,
    ]
}
impl Counts {
    fn capture(budget: &Budget) -> Self {
        Self {
            outer_exact: exact_counts(&budget.exact),
            literal: [
                budget.literal.attempted,
                budget.literal.returned,
                budget.literal.bit_visits_attempted,
                budget.literal.bit_visits_admitted,
                budget.literal.integer_ratio_steps,
            ],
            literal_nested_exact: exact_counts(&budget.literal.exact),
        }
    }
}

#[derive(Clone, Debug)]
pub struct SlotInput {
    pub duration_word: u64,
    pub read_price_word: u64,
}
#[derive(Clone, Debug)]
pub struct Inputs {
    pub sources: SourcePins,
    pub controller: Controller,
    pub latency_word: u64,
    pub repair_word: u64,
    pub slots: Vec<SlotInput>,
}
#[derive(Clone, Debug, Default)]
pub struct SlotReturn {
    pub read_fee: Option<Dyadic>,
    pub latency_product_word: Option<u64>,
    pub latency_product: Option<Dyadic>,
    pub read_vs_repair: Option<Ordering>,
    pub maximum_extra_fee: Option<Dyadic>,
    pub term: Option<Dyadic>,
    pub cumulative_sum: Option<Dyadic>,
    pub complete: bool,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Decision {
    /// Conditional on original source identity and the declared RN contract.
    SufficientForIdenticalEdgeFeeWords,
    /// A conservative sufficient test did not establish equality.
    NotEstablished,
}
#[derive(Clone, Debug, Default)]
pub struct Prefix {
    pub started: bool,
    pub completed: bool,
    pub rejected_reentry: bool,
    pub phase: &'static str,
    pub failed_phase: Option<&'static str>,
    pub input_slot_count: usize,
    pub inputs: Option<Inputs>,
    pub before: Option<Counts>,
    pub after: Option<Counts>,
    pub zero: Option<Dyadic>,
    pub repair_fee: Option<Dyadic>,
    pub slots: Vec<SlotReturn>,
    pub current_slot: Option<usize>,
    pub common_exponent: Option<i32>,
    pub sum: Option<Dyadic>,
    pub lattice_limit: Option<Dyadic>,
    pub finite_limit: Option<Dyadic>,
    pub lattice_comparison: Option<Ordering>,
    pub finite_comparison: Option<Ordering>,
    pub decision: Option<Decision>,
    pub last_literal_from_this_call: Option<rn::LastOperation>,
    pub error: Option<Error>,
}
impl Prefix {
    fn pristine(&self) -> bool {
        !self.started
            && !self.completed
            && !self.rejected_reentry
            && self.phase.is_empty()
            && self.failed_phase.is_none()
            && self.input_slot_count == 0
            && self.inputs.is_none()
            && self.before.is_none()
            && self.after.is_none()
            && self.zero.is_none()
            && self.repair_fee.is_none()
            && self.slots.is_empty()
            && self.current_slot.is_none()
            && self.common_exponent.is_none()
            && self.sum.is_none()
            && self.lattice_limit.is_none()
            && self.finite_limit.is_none()
            && self.lattice_comparison.is_none()
            && self.finite_comparison.is_none()
            && self.decision.is_none()
            && self.last_literal_from_this_call.is_none()
            && self.error.is_none()
    }
}

/// The output borrows its immutable law and has no parameter mutation method.
/// An insufficient test is a returned calculation, not an error or a defect claim.
#[derive(Debug)]
pub struct Certificate<'a> {
    law: &'a LawCapsule33,
    common_exponent: i32,
    sum: Dyadic,
    lattice_limit: Dyadic,
    decision: Decision,
}
impl<'a> Certificate<'a> {
    pub fn originating_law(&self) -> &'a LawCapsule33 {
        self.law
    }
    pub fn sources(&self) -> &SourcePins {
        self.law.sources()
    }
    pub fn quantum_exponent(&self) -> i32 {
        self.common_exponent
    }
    pub fn exact_upper_sum(&self) -> &Dyadic {
        &self.sum
    }
    pub fn exact_lattice_limit(&self) -> &Dyadic {
        &self.lattice_limit
    }
    pub fn decision(&self) -> Decision {
        self.decision
    }
    pub fn original_source_and_rn_contract_authenticated(&self) -> bool {
        false
    }
    pub fn complete_trace_or_public_feature_identity(&self) -> bool {
        false
    }
    pub fn original_policy_or_ndu_identity(&self) -> bool {
        false
    }
    pub fn model_edit_or_production_authority(&self) -> bool {
        false
    }
}

/// Inspect canonical components without invoking a new arithmetic operation.
/// All imported words are nonnegative and finite. The minimum canonical
/// exponent gives the largest common power-of-two grid of the nonzero values.
fn include_grid(value: &Dyadic, exponent: &mut Option<i32>) -> Result<()> {
    let (negative, next, limbs) = value.components();
    if negative || next < -1074 {
        return Err(Error::Source("NONNEGATIVE_FINITE_F64_GRID"));
    }
    if !limbs.is_empty() {
        *exponent = Some(match *exponent {
            None => next,
            Some(previous) => previous.min(next),
        });
    }
    Ok(())
}
fn difference(after: u64, before: u64) -> Result<u64> {
    after.checked_sub(before).ok_or(Error::CounterOverflow)
}

/// One non-replayed source-level sufficient-condition calculation. Existing
/// Budget counters/limits are inherited, never reset. Caller retains Prefix
/// and Budget on every Result. No input/output file or owner is opened here.
pub fn certify<'a>(
    law: &'a LawCapsule33,
    budget: &mut Budget,
    prefix: &mut Prefix,
) -> Result<Certificate<'a>> {
    if !prefix.pristine() {
        prefix.rejected_reentry = true;
        return Err(Error::PrefixReused);
    }
    prefix.started = true;
    prefix.phase = "INPUT_SNAPSHOT";
    prefix.input_slot_count = law.slots().len();
    let before = Counts::capture(budget);
    prefix.before = Some(before.clone());
    let result = (|| -> Result<Certificate<'a>> {
        if law.slots().len() != SLOT_COUNT || law.controller().history.len() > 3 {
            return Err(Error::Source("BOUNDED_INPUT_SNAPSHOT"));
        }
        let inputs = Inputs {
            sources: law.sources().clone(),
            controller: law.controller().clone(),
            latency_word: law.latency_word(),
            repair_word: law.repair_word(),
            slots: law
                .slots()
                .iter()
                .map(|slot| SlotInput {
                    duration_word: slot.duration_word,
                    read_price_word: slot.read_price_word,
                })
                .collect(),
        };
        // Retain actual public inputs before semantic admission.
        prefix.inputs = Some(inputs.clone());
        prefix.phase = "INITIAL_CONTROLLER_AND_PUBLIC_FEES";
        law.require_initial_controller().map_err(Error::Source)?;
        rn::nonnegative(inputs.latency_word)?;
        rn::nonnegative(inputs.repair_word)?;
        for slot in &inputs.slots {
            rn::nonnegative(slot.read_price_word)?;
            rn::finite(slot.duration_word)?;
            if rn::numeric_key(slot.duration_word)? <= rn::SIGN {
                return Err(Error::Source("POSITIVE_DURATION"));
            }
        }

        prefix.phase = "ZERO_AND_REPAIR";
        let zero = Dyadic::from_scaled_i64(0, 0, &mut budget.exact)?;
        prefix.zero = Some(zero.clone());
        let mut sum = zero;
        prefix.sum = Some(sum.clone());
        let repair = Dyadic::from_f64_word(inputs.repair_word, &mut budget.exact)?;
        prefix.repair_fee = Some(repair.clone());
        include_grid(&repair, &mut prefix.common_exponent)?;

        for (tick, slot) in inputs.slots.iter().enumerate() {
            prefix.current_slot = Some(tick);
            prefix.slots.push(SlotReturn::default());
            prefix.phase = "READ_FEE_DECODE";
            let read = Dyadic::from_f64_word(slot.read_price_word, &mut budget.exact)?;
            prefix.slots[tick].read_fee = Some(read.clone());
            include_grid(&read, &mut prefix.common_exponent)?;

            prefix.phase = "LITERAL_LATENCY_PRODUCT";
            let latency_word =
                rn::multiply(inputs.latency_word, slot.duration_word, &mut budget.literal)?;
            prefix.slots[tick].latency_product_word = Some(latency_word);
            rn::nonnegative(latency_word)?;
            prefix.phase = "LATENCY_PRODUCT_DECODE";
            let latency = Dyadic::from_f64_word(latency_word, &mut budget.exact)?;
            prefix.slots[tick].latency_product = Some(latency.clone());
            include_grid(&latency, &mut prefix.common_exponent)?;

            prefix.phase = "MAXIMUM_EXTRA_FEE";
            let comparison = read.compare(&repair, &mut budget.exact)?;
            prefix.slots[tick].read_vs_repair = Some(comparison);
            let maximum = if comparison == Ordering::Greater {
                &read
            } else {
                &repair
            };
            prefix.slots[tick].maximum_extra_fee = Some(maximum.clone());
            prefix.phase = "SLOT_UPPER_SUM";
            let term = latency.add(maximum, &mut budget.exact)?;
            prefix.slots[tick].term = Some(term.clone());
            prefix.phase = "CUMULATIVE_UPPER_SUM";
            sum = sum.add(&term, &mut budget.exact)?;
            prefix.slots[tick].cumulative_sum = Some(sum.clone());
            prefix.sum = Some(sum.clone());
            prefix.slots[tick].complete = true;
        }

        let exponent = match prefix.common_exponent {
            Some(value) => value,
            None => 0, // All costs are numerical zero; choose h=1.
        };
        prefix.phase = "LATTICE_BOUND";
        let bound_exponent = exponent.checked_add(53).ok_or(Error::CounterOverflow)?;
        let lattice = Dyadic::from_scaled_i64(1, bound_exponent, &mut budget.exact)?;
        prefix.lattice_limit = Some(lattice.clone());
        prefix.phase = "FINITE_BOUND";
        let finite = Dyadic::from_f64_word(MAX_F64, &mut budget.exact)?;
        prefix.finite_limit = Some(finite.clone());
        prefix.phase = "COMPARE_LATTICE_BOUND";
        let lattice_comparison = sum.compare(&lattice, &mut budget.exact)?;
        prefix.lattice_comparison = Some(lattice_comparison);
        prefix.phase = "COMPARE_FINITE_BOUND";
        let finite_comparison = sum.compare(&finite, &mut budget.exact)?;
        prefix.finite_comparison = Some(finite_comparison);
        let decision =
            if lattice_comparison != Ordering::Greater && finite_comparison != Ordering::Greater {
                Decision::SufficientForIdenticalEdgeFeeWords
            } else {
                Decision::NotEstablished
            };
        prefix.decision = Some(decision);

        prefix.phase = "FINAL_OPERATION_CENSUS";
        let after = Counts::capture(budget);
        if prefix.slots.len() != SLOT_COUNT
            || prefix.slots.iter().any(|s| !s.complete)
            || difference(after.outer_exact[0], before.outer_exact[0])? != OUTER_WIDE_OPERATIONS
            || difference(after.outer_exact[1], before.outer_exact[1])? != OUTER_WIDE_OPERATIONS
            || difference(after.literal[0], before.literal[0])? != LITERAL_MULTIPLICATIONS
            || difference(after.literal[1], before.literal[1])? != LITERAL_MULTIPLICATIONS
        {
            return Err(Error::Source("RETURNED_OPERATION_CENSUS"));
        }
        Ok(Certificate {
            law,
            common_exponent: exponent,
            sum,
            lattice_limit: lattice,
            decision,
        })
    })();
    prefix.after = Some(Counts::capture(budget));
    if budget.literal.attempted > before.literal[0] {
        prefix.last_literal_from_this_call = budget.literal.last.clone();
    }
    match &result {
        Ok(_) => {
            prefix.completed = true;
            prefix.phase = "CONDITIONAL_CALCULATION_RETURNED";
        }
        Err(error) => {
            prefix.failed_phase = Some(prefix.phase);
            prefix.error = Some(error.clone());
            prefix.phase = "REFUSED_WITH_RETAINED_PREFIX";
        }
    }
    result
}
