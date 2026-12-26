//! Conservative gates for exact ratios of the supplied Q32 probabilities.
//! This does not authenticate the actual assignment law. Point estimates and
//! their rounded-weight ESS diagnostics retain their original arithmetic.
//!
//! C=2^80. Outward prefix bounds use floor(L*e/b), ceil(U*e/b) directly;
//! certified U<=50*C makes every numerator <2^118. At n<=1,000,000,
//! A=sum(L)<2^106 and B=sum(U^2)<2^192. S*A^2 and an i64 Q32 threshold*B
//! are respectively <2^244 and <2^255, so the comparison fits fixed u256.

use std::cmp::Ordering;

#[path = "propensity_support_math.rs"]
mod math;
use math::U256;

const SCALE: u64 = 1_u64 << 32;
const PRECISION: u32 = 80;
const C: u128 = 1_u128 << PRECISION;
const MAX_ROWS: usize = 1_000_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum SupportError {
    Arithmetic,
    WeightLimit,
    NumericResolution,
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct Interval {
    lower: u128,
    upper: u128,
    positive: bool,
}

impl Interval {
    pub(crate) const UNIT: Self = Self {
        lower: C,
        upper: C,
        positive: true,
    };

    pub(crate) fn advance(
        self,
        behavior: u64,
        evaluation: u64,
        maximum_raw: i64,
    ) -> Result<Self, SupportError> {
        if behavior == 0
            || behavior > SCALE
            || evaluation > SCALE
            || maximum_raw <= 0
            || i128::from(maximum_raw) > 50 * i128::from(SCALE)
        {
            return Err(SupportError::Arithmetic);
        }
        let denominator = u128::from(behavior);
        let lower = self
            .lower
            .checked_mul(u128::from(evaluation))
            .ok_or(SupportError::Arithmetic)?
            / denominator;
        let upper = self
            .upper
            .checked_mul(u128::from(evaluation))
            .ok_or(SupportError::Arithmetic)?
            .div_ceil(denominator);
        let limit = (maximum_raw as u128) << (PRECISION - 32);
        if lower > limit {
            return Err(SupportError::WeightLimit);
        }
        if upper > limit {
            // A crossing interval is unresolved, not proof of a ceiling breach.
            return Err(SupportError::NumericResolution);
        }
        Ok(Self {
            lower,
            upper,
            positive: self.positive && evaluation != 0,
        })
    }
}

#[derive(Clone, Copy, Debug)]
enum Equality {
    Empty,
    OneStep { behavior: u64, evaluation: u64 },
    Unproved,
}

#[derive(Clone, Debug)]
pub(crate) struct Accumulator {
    lower_sum: u128,
    upper_squares: U256,
    count: usize,
    positive: usize,
    equality: Equality,
}

impl Accumulator {
    pub(crate) fn new() -> Self {
        Self {
            lower_sum: 0,
            upper_squares: U256::default(),
            count: 0,
            positive: 0,
            equality: Equality::Empty,
        }
    }

    pub(crate) fn add_one_step(
        &mut self,
        behavior: u64,
        evaluation: u64,
        maximum_raw: i64,
    ) -> Result<(), SupportError> {
        let interval = Interval::UNIT.advance(behavior, evaluation, maximum_raw)?;
        self.push(interval)?;
        self.equality = if evaluation == 0 {
            Equality::Unproved
        } else {
            match self.equality {
                Equality::Empty => Equality::OneStep {
                    behavior,
                    evaluation,
                },
                Equality::OneStep {
                    behavior: old_b,
                    evaluation: old_e,
                } if u128::from(evaluation) * u128::from(old_b)
                    == u128::from(old_e) * u128::from(behavior) =>
                {
                    self.equality
                }
                Equality::OneStep { .. } | Equality::Unproved => Equality::Unproved,
            }
        };
        Ok(())
    }

    pub(crate) fn add_prefix(&mut self, interval: Interval) -> Result<(), SupportError> {
        self.push(interval)?;
        self.equality = Equality::Unproved;
        Ok(())
    }

    fn push(&mut self, interval: Interval) -> Result<(), SupportError> {
        let count = self
            .count
            .checked_add(1)
            .filter(|count| *count <= MAX_ROWS)
            .ok_or(SupportError::Arithmetic)?;
        let lower_sum = self
            .lower_sum
            .checked_add(interval.lower)
            .ok_or(SupportError::Arithmetic)?;
        let upper_squares = self
            .upper_squares
            .checked_add(U256::square(interval.upper))
            .ok_or(SupportError::Arithmetic)?;
        self.lower_sum = lower_sum;
        self.upper_squares = upper_squares;
        self.count = count;
        self.positive += usize::from(interval.positive);
        Ok(())
    }

    /// True means the exact probability-ratio ESS is certified above the floor.
    /// False means below the floor OR unresolved at this fixed precision.
    pub(crate) fn certifies(&self, minimum_raw: i128) -> Result<bool, SupportError> {
        let minimum = u64::try_from(minimum_raw).map_err(|_| SupportError::Arithmetic)?;
        if minimum == 0 || minimum > i64::MAX as u64 {
            return Err(SupportError::Arithmetic);
        }
        if self.positive == 0 || u128::from(minimum) > self.positive as u128 * u128::from(SCALE) {
            return Ok(false);
        }
        // Exact nonnegative weights have ESS>=1. Positivity is tracked from the
        // original e values, never inferred from the possibly zero lower bound.
        if minimum <= SCALE {
            return Ok(true);
        }
        if self.positive == self.count && matches!(self.equality, Equality::OneStep { .. }) {
            return Ok(true); // Exact cross-products proved all positive ratios equal.
        }
        let left = U256::square(self.lower_sum)
            .checked_mul(SCALE)
            .ok_or(SupportError::Arithmetic)?;
        let right = self
            .upper_squares
            .checked_mul(minimum)
            .ok_or(SupportError::Arithmetic)?;
        Ok(left.cmp(&right) != Ordering::Less)
    }
}
